# k8s-readonly-client Specification

## Purpose
Define o contrato de leitura segura e defensiva da API do Kubernetes a partir do `current-context` do kubeconfig local, garantindo operação estritamente somente leitura e classificação consistente de erros de ambiente.

## Requirements

### Requirement: Leitura fixa do current-context no startup
O sistema SHALL carregar apenas o `current-context` configurado no kubeconfig da estação de trabalho no momento em que a aplicação inicia, sem oferecer troca de contexto ou seleção de múltiplos clusters.

#### Scenario: Startup com kubeconfig válido
- **WHEN** a aplicação inicia com um kubeconfig contendo `current-context` válido
- **THEN** o cliente de leitura usa exclusivamente esse contexto e expõe o nome do contexto e o namespace padrão configurado nele

#### Scenario: Kubeconfig ausente ou sem current-context
- **WHEN** a aplicação inicia sem arquivo kubeconfig acessível ou sem `current-context` definido
- **THEN** o sistema retorna um erro tipado de configuração sem lançar stack trace não tratado para a interface

### Requirement: Operação estritamente somente leitura
O sistema SHALL executar exclusivamente operações de leitura (`list`/`get`) na API do Kubernetes e MUST NOT expor nem invocar operações de escrita (`create`, `patch`, `replace`, `delete`, `apply`, `scale`).

#### Scenario: Inspeção de recursos do namespace
- **WHEN** o dashboard solicita Namespaces, Pods, Deployments, Services, EndpointSlices ou Events
- **THEN** apenas chamadas de leitura são executadas contra a API do Kubernetes

#### Scenario: Verificação automatizada de guarda somente leitura
- **WHEN** a suíte de testes de guarda é executada sobre o código-fonte do projeto
- **THEN** os testes falham caso qualquer chamada de mutação do SDK Kubernetes seja detectada

### Requirement: Normalização defensiva de campos ausentes
O sistema SHALL tratar campos ausentes ou nulos na resposta da API do Kubernetes sem falhar, diferenciando ausência de dado de erro de comunicação.

#### Scenario: Deployment sem readyReplicas
- **WHEN** a API retorna um Deployment cujo campo `status.readyReplicas` está ausente
- **THEN** o sistema normaliza `ready_replicas` como `0` e preserva `desired_replicas` e as condições de disponibilidade

#### Scenario: EndpointSlice sem endereços
- **WHEN** a API retorna um `EndpointSlice` sem o campo `endpoints` ou com lista vazia, ou quando nenhum `EndpointSlice` corresponde a um `Service`
- **THEN** o sistema marca o `Service` como sem endpoints prontos (`0` endereços) sem lançar exceção

#### Scenario: Pod em falha com waiting e lastState
- **WHEN** a API retorna um Pod com `containerStatuses` contendo `state.waiting.reason` (ex.: `CrashLoopBackOff`) ou `lastState.terminated.reason` (ex.: `OOMKilled`)
- **THEN** o sistema extrai a contagem total de reinícios, o estado de prontidão (`ready`), o motivo atual/anterior da falha e se há `readinessProbe` declarada nos containers

### Requirement: Classificação tipada de falhas de ambiente
O sistema SHALL classificar falhas de comunicação, autenticação e autorização em categorias explícitas e isoladas por tipo de recurso.

#### Scenario: Cluster inacessível
- **WHEN** o servidor definido no `current-context` não responde (timeout, DNS ou conexão recusada)
- **THEN** o sistema classifica o erro como `UNREACHABLE` com mensagem orientada ao operador

#### Scenario: Credencial expirada ou inválida
- **WHEN** a API retorna `401 Unauthorized` ou erro de token/certificado expirado
- **THEN** o sistema classifica o erro como `AUTH_EXPIRED` com orientação para renovar a credencial

#### Scenario: Permissão negada para um recurso específico
- **WHEN** a API retorna `403 Forbidden` ao listar um tipo de recurso (ex.: `events` ou `endpointslices`) enquanto outros recursos respondem normalmente
- **THEN** o sistema classifica apenas aquele recurso como `FORBIDDEN` e retorna normalmente os dados dos demais recursos acessíveis

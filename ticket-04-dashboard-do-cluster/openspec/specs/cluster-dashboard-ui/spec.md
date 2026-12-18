# cluster-dashboard-ui Specification

## Purpose
Define o comportamento observável da interface local do dashboard de triagem de cluster Kubernetes, cobrindo visualização de recursos, filtragem, atualização periódica, semântica honesta de prontidão e degradação graciosa em cenários de falha.

## Requirements

### Requirement: Visão mínima de triagem por namespace
A interface SHALL exibir o contexto corrente conectado e, para o namespace selecionado, listar: Pods (estado, prontidão, contagem de reinícios e motivo quando em falha), Deployments (réplicas prontas sobre desejadas e condição), Services (indicando se possuem endpoint via `EndpointSlice`) e Eventos recentes.

#### Scenario: Namespace com workloads ativos
- **WHEN** o operador seleciona um namespace com Deployments, Pods, Services e Events (ex.: `kube-news-dev` ou `fake-shop-dev`)
- **THEN** a interface exibe todas as quatro seções preenchidas com os dados normalizados do cluster

#### Scenario: Service sem endpoints prontos
- **WHEN** um `Service` no namespace selecionado não possui `EndpointSlice` com endereços prontos
- **THEN** a interface indica explicitamente que o Service está sem endpoints

### Requirement: Filtro por namespace com fallback em 403 e busca por nome
A interface SHALL permitir selecionar o namespace do cluster e filtrar os recursos exibidos por trecho do nome.

#### Scenario: Listagem de namespaces permitida
- **WHEN** o usuário tem permissão para listar namespaces do cluster
- **THEN** a interface exibe um seletor com os namespaces disponíveis, pré-selecionando o namespace do `current-context` (ou `default`)

#### Scenario: Listagem de namespaces negada (403 Forbidden)
- **WHEN** a listagem de namespaces retorna `FORBIDDEN`
- **THEN** a interface exibe um aviso claro, usa o namespace do `current-context` (ou `default`) como fallback e disponibiliza um campo de texto para o operador informar manualmente outro namespace

#### Scenario: Busca por nome
- **WHEN** o operador digita um termo no campo de busca por nome
- **THEN** Pods, Deployments, Services e Events exibidos são filtrados de forma case-insensitive pelo termo informado

### Requirement: Atualização periódica por polling a cada 30 segundos
A interface SHALL atualizar automaticamente os dados do namespace selecionado a cada 30 segundos e oferecer um controle manual de atualização imediata, exibindo o horário da última coleta.

#### Scenario: Ciclo automático de polling
- **WHEN** o dashboard permanece aberto com um namespace selecionado
- **THEN** os dados são recarregados automaticamente a cada 30 segundos sem perda do namespace selecionado nem do filtro de busca

#### Scenario: Atualização manual
- **WHEN** o operador aciona o botão de atualizar
- **THEN** os dados do namespace selecionado são recarregados imediatamente e o timestamp da última atualização é atualizado

### Requirement: Semântica honesta de prontidão ("Pronto" != "Saudável")
A interface MUST NOT rotular objetos como "Saudáveis" com base apenas no estado `Ready` do Kubernetes e SHALL deixar explícito que a prontidão reflete apenas o estado reportado pelo kubelet, sinalizando quando um Pod não declara `readinessProbe`.

#### Scenario: Pod pronto sem readinessProbe
- **WHEN** um Pod está `Running` e `Ready` sem `readinessProbe` declarada nos seus containers
- **THEN** a interface exibe o estado como `Pronto (K8s)` e sinaliza que não há `readinessProbe` configurada

### Requirement: Degradação graciosa nos cenários de falha do ambiente
A interface SHALL tratar falhas totais e parciais sem renderizar tela em branco nem expor stack trace ao operador.

#### Scenario: Cluster inacessível ou credencial expirada
- **WHEN** a comunicação com o cluster retorna `UNREACHABLE` ou `AUTH_EXPIRED`
- **THEN** a interface exibe um banner claro explicando a causa, o `current-context` afetado e a ação recomendada, sem stack trace

#### Scenario: Permissão negada parcial (403 Forbidden)
- **WHEN** um ou mais tipos de recurso retornam `FORBIDDEN` enquanto outros retornam dados com sucesso
- **THEN** a interface renderiza normalmente os blocos acessíveis e exibe um aviso isolado de permissão negada apenas nos blocos afetados

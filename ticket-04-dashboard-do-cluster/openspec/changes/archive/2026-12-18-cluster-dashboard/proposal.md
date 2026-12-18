## Why

Toda triagem de incidentes em Kubernetes começa com a mesma sequência repetitiva de seis a dez comandos no terminal para montar o retrato de um namespace. Construir um dashboard local somente leitura conectado ao `current-context` do kubeconfig encurta os primeiros minutos de cada chamado sem substituir o terminal.

## What Changes

- Criação de uma aplicação web local em Python + Streamlit (projeto único) para inspeção somente leitura do cluster apontado pelo `current-context` do kubeconfig no startup.
- Implementação de uma fachada somente leitura (`K8sReadOnlyClient`) sobre o cliente oficial `kubernetes` do Python, expondo apenas operações `list_*` (Namespaces, Pods, Deployments, Services, EndpointSlices e Events), acompanhada de teste automatizado de guarda contra métodos de escrita e RBAC de referência.
- Normalização defensiva dos objetos retornados pela API do Kubernetes (campos ausentes tratados como `0`/vazio, extração de motivos de falha em `waiting`/`terminated`, associação de `Service` com `EndpointSlice` via label `kubernetes.io/service-name`, e distinção explícita entre "Pronto (K8s)" e saúde funcional).
- Atualização automática via polling a cada 30 segundos (com botão de atualização manual), filtro por namespace (com fallback para o namespace do contexto e entrada manual se `list_namespace` retornar `403`) e busca por nome.
- Tratamento gracioso e isolado por recurso para os três cenários de falha de ambiente: cluster inacessível, credencial expirada e permissão negada parcial (`403 Forbidden`).

## Capabilities

### New Capabilities
- `k8s-readonly-client`: Camada de acesso somente leitura à API do Kubernetes usando o `current-context` do kubeconfig, com normalização defensiva de recursos, classificação tipada de erros de ambiente e guarda automatizada contra operações de escrita.
- `cluster-dashboard-ui`: Interface web local em Streamlit exibindo namespaces, pods, deployments, services com status de endpoint via `EndpointSlice` e eventos recentes, com filtro por namespace, busca por nome, polling a cada 30s e degradação graciosa em falhas.

### Modified Capabilities

## Impact

- **Novo código Python**: `app.py`, pacote `k8s/` (`client.py`, `models.py`), `tests/` (unitários e guarda read-only), `requirements.txt` / `pyproject.toml`.
- **Documentação**: PRD (`docs/prd.md`), TRD (`docs/trd.md`), 5 ADRs (`docs/adrs/`) e RBAC de referência (`docs/rbac-readonly.yaml`).
- **Dependências externas**: `streamlit`, `kubernetes`, `pytest`.
- **API do Kubernetes**: consumo somente leitura de `v1` (`namespaces`, `pods`, `services`, `events`), `apps/v1` (`deployments`) e `discovery.k8s.io/v1` (`endpointslices`).

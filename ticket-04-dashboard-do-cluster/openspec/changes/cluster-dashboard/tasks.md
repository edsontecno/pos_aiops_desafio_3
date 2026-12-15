## 1. Setup do projeto

- [x] 1.1 Criar estrutura de diretórios (`k8s/`, `tests/`) e `requirements.txt` com `streamlit`, `kubernetes` e `pytest`, verificando a instalação das dependências em ambiente Python local
- [x] 1.2 Validar os documentos de spec (`docs/prd.md`, `docs/trd.md`, `docs/adrs/`, `docs/rbac-readonly.yaml`) e confirmar que `openspec validate cluster-dashboard --strict` passa sem erros

## 2. Modelos e normalização defensiva (`k8s/models.py`)

- [x] 2.1 Implementar dataclasses e funções de normalização para Pods (phase, ready, restartCount, motivo de `waiting`/`lastState.terminated`, presença de `readinessProbe`), Deployments (`readyReplicas` ausente -> `0`, `desired`, `Available`), Services + `EndpointSlice` (agrupados por `kubernetes.io/service-name`, ausência de `endpoints` -> `0`) e Events (ordenação por timestamp mais recente)
- [x] 2.2 Criar testes unitários em `tests/test_models.py` cobrindo campos ausentes, Pod em `CrashLoopBackOff`/`OOMKilled`, Pod pronto sem `readinessProbe` e Service sem `EndpointSlice`, verificando que `pytest tests/test_models.py` passa

## 3. Cliente Kubernetes somente leitura (`k8s/client.py`)

- [x] 3.1 Implementar `K8sReadOnlyClient` carregando apenas o `current-context` do kubeconfig no startup, expondo exclusivamente operações `list_*` com `_request_timeout` curto e retornando resultados tipados (`ResourceResult` com classificação `UNREACHABLE`, `AUTH_EXPIRED`, `FORBIDDEN`, `ERROR`)
- [x] 3.2 Criar testes unitários em `tests/test_client.py` simulando os 3 cenários de falha (cluster inacessível, 401/credencial expirada, 403 parcial) e `tests/test_readonly_guard.py` garantindo ausência de chamadas de mutação do SDK, verificando que `pytest` passa integralmente

## 4. Interface Streamlit (`app.py`)

- [x] 4.1 Implementar cabeçalho com `current-context`, seletor de namespace com fallback para o namespace do contexto + campo manual em caso de `403 Forbidden` em `list_namespace`, campo de busca por nome (case-insensitive) e botão de atualização manual
- [x] 4.2 Implementar fragmento `@st.fragment(run_every="30s")` exibindo Deployments, Pods (com nota explícita de `Pronto (K8s)` != `Saudável` e indicação de ausência de `readinessProbe`), Services com status de `EndpointSlice` e Events recentes, com tratamento isolado de erros por bloco e sem stack trace

## 5. Validação contra cluster real e evidências

- [x] 5.1 Subir os workloads `kube-news` e `fake-shop` em namespaces separados no cluster local via `./scripts/manifests.sh apply` e validar o dashboard funcionando contra o `current-context` real
- [x] 5.2 Exercitar e registrar evidências dos três cenários de falha do ambiente (cluster inacessível, credencial expirada e permissão parcial `403` usando `docs/rbac-readonly.yaml` restrito), confirmando ausência de tela em branco e de stack trace

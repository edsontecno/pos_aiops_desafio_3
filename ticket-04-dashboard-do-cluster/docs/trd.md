# TRD — Dashboard Local do Cluster Kubernetes

## 1. Arquitetura

Aplicação em projeto único Python com **Streamlit** para interface web local e o cliente oficial **`kubernetes`** para comunicação somente leitura com o `kube-apiserver`.

```
  ~/.kube/config (current-context no startup)
         |
         v
  +------------------------------------------------------+
  | k8s/client.py  (K8sReadOnlyClient)                   |
  | - CoreV1Api, AppsV1Api, DiscoveryV1Api               |
  | - Apenas operacoes list_* com timeout curto          |
  | - Classificacao de erros: UNREACHABLE | AUTH_EXPIRED |
  |   FORBIDDEN | ERROR                                  |
  +--------------------------+---------------------------+
                             |
                             v
  +------------------------------------------------------+
  | k8s/models.py  (Normalizacao defensiva)              |
  | - PodSummary, DeploymentSummary, ServiceSummary,     |
  |   EventSummary, ResourceResult[T]                    |
  +--------------------------+---------------------------+
                             |
                             v
  +------------------------------------------------------+
  | app.py  (Streamlit UI)                               |
  | - Seletor de namespace (com fallback em 403)         |
  | - Busca por nome + botao "Atualizar"                 |
  | - @st.fragment(run_every="30s")                      |
  +------------------------------------------------------+
```

## 2. Mapeamento da API Kubernetes

| Recurso | API / Grupo | Chamada SDK | Observações de normalização |
|---|---|---|---|
| Namespaces | `v1` | `CoreV1Api.list_namespace` | Se `403`, fallback para namespace do `current-context` + input manual |
| Pods | `v1` | `CoreV1Api.list_namespaced_pod` | Extrai `phase`, `ready`, soma de `restartCount`, `waiting.reason`, `lastState.terminated.reason` e presença de `readinessProbe` |
| Deployments | `apps/v1` | `AppsV1Api.list_namespaced_deployment` | `status.ready_replicas or 0`, `spec.replicas or 0`, condição `Available` |
| Services | `v1` | `CoreV1Api.list_namespaced_service` | Cruza com `EndpointSlice` pela label `kubernetes.io/service-name` |
| EndpointSlices | `discovery.k8s.io/v1` | `DiscoveryV1Api.list_namespaced_endpoint_slice` | `endpoints` ausente ou `None` -> `0` endereços prontos; conta endereços com `conditions.ready is not False` |
| Events | `v1` | `CoreV1Api.list_namespaced_event` | Ordenação por `last_timestamp` / `event_time` / `first_timestamp` (mais recente primeiro) |

## 3. Tratamento de Erros e Resiliência

Cada chamada retorna um `ResourceResult[T]` contendo `items`, `error_kind` (`None | UNREACHABLE | AUTH_EXPIRED | FORBIDDEN | ERROR`) e `error_message`:

- **Cluster inacessível (`UNREACHABLE`):** timeout de conexão/leitura (`_request_timeout=(3, 5)`), `MaxRetryError`, `NewConnectionError`, DNS inválido. Banner global no topo sem stack trace.
- **Credencial expirada (`AUTH_EXPIRED`):** `ApiException` com status `401` ou erro de autenticação/token expirado. Banner global orientando renovação de credencial.
- **Permissão negada (`FORBIDDEN`):** `ApiException` com status `403`. Isolado por tipo de recurso — os demais blocos continuam renderizando normalmente.

## 4. Garantia Estrutural de Somente Leitura

1. **Encapsulamento:** `K8sReadOnlyClient` é o único módulo que importa `kubernetes.client` e expõe apenas métodos `list_*`.
2. **Guarda automatizada:** `tests/test_readonly_guard.py` inspeciona o código-fonte do projeto e falha caso qualquer chamada de escrita (`create_`, `patch_`, `replace_`, `delete_`, `connect_`, `apply`) seja encontrada.
3. **RBAC de referência:** `docs/rbac-readonly.yaml` define o conjunto mínimo de permissões (`verbs: ["get", "list"]`).

## 5. ADRs Relacionados

- [ADR-001 — Linguagem e Stack](adrs/001-linguagem-e-stack.md)
- [ADR-002 — Comunicação com a API do Kubernetes](adrs/002-comunicacao-api-k8s.md)
- [ADR-003 — Estratégia de Atualização da Tela](adrs/003-estrategia-atualizacao.md)
- [ADR-004 — Fonte de Endpoints (EndpointSlice)](adrs/004-fonte-endpoints.md)
- [ADR-005 — Recorte da Primeira Fatia](adrs/005-recorte-primeira-fatia.md)

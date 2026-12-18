## Context

Ver `proposal.md` para a motivação e o escopo. O projeto é uma aplicação local somente leitura para um time de infraestrutura inspecionar rapidamente um namespace do `current-context` do kubeconfig. O repositório já contém os manifests dos workloads de validação (`kube-news` e `fake-shop`) em `manifests/`.

## Goals / Non-Goals

**Goals:**
- Manter arquitetura simples em um único projeto Python (backend de leitura + UI Streamlit), fácil de instalar e manter por um time de infraestrutura.
- Isolar toda a comunicação com a API do Kubernetes em uma fachada estritamente somente leitura (`K8sReadOnlyClient`), verificável por testes automatizados.
- Garantir degradação graciosa por recurso (erros `403` em um recurso não derrubam os demais) e clareza semântica entre `Ready (K8s)` e saúde funcional.

**Non-Goals:**
- Suporte multicluster ou troca de contexto dentro da aplicação.
- Qualquer operação de escrita (`apply`, `delete`, `scale`, `restart`, `exec`).
- Logs em streaming, visualização de YAML bruto, métricas de CPU/memória ou histórico persistido de eventos.

## Decisions

As 5 decisões arquiteturais em aberto estão detalhadas em ADRs dedicados em `docs/adrs/`:

1. **Linguagem e stack (`ADR-001`)**: Python + Streamlit em projeto único.
   - *Alternativas descartadas*: Go + HTML/HTMX (mais boilerplate de build/templates para o time de infra) e React + FastAPI (dois runtimes e pipeline de build frontend desnecessário para uma ferramenta local).
2. **Comunicação com a API K8s (`ADR-002`)**: Cliente oficial `kubernetes` do Python (`CoreV1Api`, `AppsV1Api`, `DiscoveryV1Api`).
   - *Alternativas descartadas*: `kubectl` como subprocesso (overhead de spawn, parsing frágil de stderr para distinguir `401`/`403`/timeout) e HTTP direto (reimplementação arriscada de kubeconfig, mTLS e auth plugins).
3. **Atualização da tela (`ADR-003`)**: Polling a cada 30 segundos com `@st.fragment(run_every="30s")` + botão manual.
   - *Alternativas descartadas*: sob demanda apenas (exige refresh manual constante durante incidentes) e Watch/Informers (complexidade de cache concorrente, reconexão e push em Streamlit sem ganho proporcional para 1 namespace).
4. **Fonte dos endpoints (`ADR-004`)**: `EndpointSlice` (`discovery.k8s.io/v1`), agrupado pela label `kubernetes.io/service-name`.
   - *Alternativas descartadas*: `Endpoints` (`v1`, depreciado no Kubernetes) e fallback híbrido (complexidade extra desnecessária para clusters modernos).
5. **Recorte da primeira fatia (`ADR-005`)**: Escopo mínimo do `descricao.md` (Namespaces, Pods, Deployments, Services+EndpointSlices, Events, filtro por namespace com fallback em `403`, busca por nome, 3 cenários de falha).

### Estrutura de módulos

```
.
├── app.py                     # Interface Streamlit e fragmento de polling (30s)
├── k8s/
│   ├── __init__.py
│   ├── client.py              # K8sReadOnlyClient (apenas list_*, erros tipados)
│   └── models.py              # Dataclasses e normalização defensiva
├── tests/
│   ├── test_models.py         # Normalização (campos ausentes, falhas, readinessProbe)
│   ├── test_client.py         # Classificação de erros (UNREACHABLE, AUTH_EXPIRED, FORBIDDEN)
│   └── test_readonly_guard.py # Guarda estática contra chamadas de escrita no SDK
├── docs/
│   ├── prd.md
│   ├── trd.md
│   ├── rbac-readonly.yaml
│   └── adrs/
└── requirements.txt
```

## Risks / Trade-offs

- **[Permissão em `discovery.k8s.io/endpointslices` ausente em RBAC legado]** → Isolar a falha de `EndpointSlice` como `FORBIDDEN` apenas na coluna/bloco de endpoints, mantendo a lista de `Services` visível e documentando a permissão em `docs/rbac-readonly.yaml`.
- **[Timeout longo do cliente HTTP em cluster inacessível travando a UI]** → Configurar `_request_timeout` curto (ex.: `(3, 5)` segundos) em todas as chamadas do `K8sReadOnlyClient`.
- **[Polling a cada 30s reexecutando a página inteira no Streamlit]** → Usar `@st.fragment(run_every="30s")` apenas no painel de dados, preservando filtros e estado da interface.

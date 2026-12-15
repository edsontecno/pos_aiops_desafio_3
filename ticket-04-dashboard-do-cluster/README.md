# Ticket 04 — Dashboard do Cluster Kubernetes

Aplicação web local, **somente leitura**, construída em **Python + Streamlit** para encurtar os primeiros minutos de triagem de um namespace usando exclusivamente o `current-context` do `kubeconfig` da estação de trabalho.

---

## Como executar localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```

Para executar a suíte de testes (incluindo a guarda de somente leitura):

```bash
pytest -v
```

Para subir os workloads de validação (`kube-news` e `fake-shop`) em namespaces separados:

```bash
./scripts/manifests.sh apply
```

---

## 1. Documentos de Spec (PRD, TRD e ADRs)

- **PRD:** [docs/prd.md](docs/prd.md)
- **TRD:** [docs/trd.md](docs/trd.md)
- **RBAC de referência (somente leitura):** [docs/rbac-readonly.yaml](docs/rbac-readonly.yaml)
- **ADRs das decisões em aberto:**
  - [ADR-001 — Linguagem e Stack (Python + Streamlit)](docs/adrs/001-linguagem-e-stack.md)
  - [ADR-002 — Comunicação com a API do Kubernetes (Cliente oficial Python)](docs/adrs/002-comunicacao-api-k8s.md)
  - [ADR-003 — Estratégia de Atualização da Tela (Polling 30s)](docs/adrs/003-estrategia-atualizacao.md)
  - [ADR-004 — Fonte de Endpoints (EndpointSlice)](docs/adrs/004-fonte-endpoints.md)
  - [ADR-005 — Recorte da Primeira Fatia](docs/adrs/005-recorte-primeira-fatia.md)

---

## 2. Artefatos do Ciclo do OpenSpec

- **Configuração OpenSpec:** [openspec/config.yaml](openspec/config.yaml)
- **Change `cluster-dashboard`:**
  - [Proposal](openspec/changes/cluster-dashboard/proposal.md)
  - [Design](openspec/changes/cluster-dashboard/design.md)
  - [Tasks](openspec/changes/cluster-dashboard/tasks.md)
  - [Spec — `k8s-readonly-client`](openspec/changes/cluster-dashboard/specs/k8s-readonly-client/spec.md)
  - [Spec — `cluster-dashboard-ui`](openspec/changes/cluster-dashboard/specs/cluster-dashboard-ui/spec.md)

---

## 3. Código

- **Interface Streamlit:** [app.py](app.py)
- **Camada Kubernetes (somente leitura e normalização defensiva):**
  - [k8s/client.py](k8s/client.py) — `K8sReadOnlyClient` (apenas `list_*`, timeout curto e classificação de erros)
  - [k8s/models.py](k8s/models.py) — normalização de Pods, Deployments, Services + EndpointSlices e Events
- **Testes automatizados:**
  - [tests/test_models.py](tests/test_models.py)
  - [tests/test_client.py](tests/test_client.py)
  - [tests/test_readonly_guard.py](tests/test_readonly_guard.py) — guarda estática contra operações de escrita
- **Dependências:** [requirements.txt](requirements.txt)
- **Workloads de validação:** [manifests/README.md](manifests/README.md) e [scripts/manifests.sh](scripts/manifests.sh)

---

## 4. Evidência de Execução

- **Evidências contra o cluster real e os 3 cenários de falha (`UNREACHABLE`, `AUTH_EXPIRED`, `403` parcial):** [docs/evidencias.md](docs/evidencias.md)

---

## 5. Observação das Skills

- **Registro do comportamento das skills `metacortex-manifests` e `triagem-alertas-k8s` durante o projeto:** [docs/observacao-skills.md](docs/observacao-skills.md)

---

## 6. Curadoria

- **Curadoria completa:** [docs/curadoria.md](docs/curadoria.md)
  - Onde a spec precisou ser corrigida durante a implementação;
  - O que o agente entendeu diferente do que foi escrito;
  - Justificativa estendida para cada uma das 5 decisões em aberto (comparando o caminho escolhido com pelo menos dois descartados, com ganhos e perdas de cada um).

# Conformidade — Manifests `kube-news` e `fake-shop`

Manifests gerados segundo o **Padrão de Manifests da Metacortex** para o ambiente `dev`:

- **`kube-news`:** namespace `kube-news-dev`, imagem `registry.metacortex.io/kube-news/kube-news:1.0.0`, diretório `manifests/kube-news/`
- **`fake-shop`:** namespace `fake-shop-dev`, imagem `registry.metacortex.io/fake-shop/fake-shop:1.0.0`, diretório `manifests/fake-shop/`

**Estado final:** `COM PENDÊNCIAS` (zero bloqueios; há itens `a validar` / `a confirmar` e avisos da regra recomendada `1.5`).

---

## Tabela de Conformidade (Regra por Regra)

| Regra | `kube-news` | `fake-shop` | Evidência (arquivo e campo) |
|---|---|---|---|
| **1.1** Nome em kebab-case | atendida | atendida | `metadata.name` (`kube-news`, `fake-shop`) em todos os arquivos |
| **1.2** Namespace `<cliente>-<ambiente>` | atendida | atendida | `metadata.namespace`: `kube-news-dev` e `fake-shop-dev` |
| **1.3** 4 rótulos obrigatórios | atendida | atendida | `metadata.labels` (`name`, `instance == namespace`, `part-of`, `managed-by: platform`) |
| **1.4** Seletor casa com pod | atendida | atendida | `Deployment.spec.selector.matchLabels` e `Service.spec.selector` casam com `spec.template.metadata.labels` |
| **1.5** Anotações `owner` e `runbook` | a confirmar (aviso) | a confirmar (aviso) | Time dono (`metacortex.io/owner`) e `metacortex.io/runbook` não informados |
| **1.6** Nome do container = `app.kubernetes.io/name` | atendida | atendida | `deployment.yaml` → `spec.template.spec.containers[0].name` |
| **2.1** `requests` e `limits` de CPU/memória | atendida (a validar) | atendida (a validar) | `deployment.yaml` → `resources` (`100m/500m`, `128Mi/512Mi`) — **a validar** após medição em regime |
| **2.2** `readinessProbe` e `livenessProbe` | atendida | a confirmar | `kube-news`: `/ready` e `/health` (`src/system-life.js`). `fake-shop`: não possui endpoints dedicados de saúde (`src/index.py`); usado `/contact` (rota estática sem consulta ao DB) temporariamente — **a confirmar** criação de `/health` e `/ready` |
| **2.3** `replicas >= 2` em `prod` | atendida (N/A em `dev`) | atendida (N/A em `dev`) | `deployment.yaml` → `spec.replicas: 1` (aceitável em `dev`) |
| **2.4** `RollingUpdate` em `prod` | atendida (N/A em `dev`) | atendida (N/A em `dev`) | Ambiente `dev` |
| **2.5** `PodDisruptionBudget` em `prod` | atendida (N/A em `dev`) | atendida (N/A em `dev`) | Ambiente `dev` com `replicas: 1` |
| **2.6** `terminationGracePeriodSeconds` | atendida | atendida | Aplicações web HTTP, não são workers de processamento longo |
| **3.1** Tag `:latest` proibida | atendida | atendida | Tag imutável `:1.0.0` em ambos os `deployment.yaml` |
| **3.2** `securityContext` obrigatório | atendida | atendida | `runAsNonRoot: true`, `runAsUser: 10001`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`, `emptyDir` em `/tmp` (cobre `PROMETHEUS_MULTIPROC_DIR=/tmp/metrics` do `fake-shop`) |
| **3.3** Segredo em texto puro proibido | atendida | atendida | Credenciais via `valueFrom.secretKeyRef` (`kube-news-db` e `fake-shop-db`) |
| **3.4** `automountServiceAccountToken: false` | atendida | atendida | Declarado em `serviceaccount.yaml` e `deployment.yaml` (nenhuma das apps usa API do Kubernetes) |
| **3.5** ServiceAccount dedicada | atendida | atendida | `serviceaccount.yaml` dedicado e referenciado em `serviceAccountName` |
| **3.6** `hostNetwork`, `hostPID`, `privileged` proibidos | atendida | atendida | Nenhum habilitado; validado pelo Trivy |
| **3.7** Imagem só de `registry.metacortex.io` | atendida | atendida | `registry.metacortex.io/kube-news/kube-news:1.0.0` e `registry.metacortex.io/fake-shop/fake-shop:1.0.0` |

---

## Pendências e Achados de Segurança no Código

1. **`fake-shop` — Endpoints de saúde (`2.2`):** o projeto (`src/index.py`) não implementa endpoints dedicados de liveness/readiness. O manifest usa `/contact` (página estática que não acessa o banco) para evitar cascata de reinícios; recomenda-se adicionar `/health` e `/ready`.
2. **Anotações de ownership (`1.5`):** adicionar `metacortex.io/owner` (e `metacortex.io/runbook`, se houver) nos manifests quando o time responsável for definido.
3. **Dimensionamento (`2.1`):** os valores iniciais de `requests`/`limits` (`100m/500m` CPU, `128Mi/512Mi` memória) devem ser validados após medição em regime.
4. **Secrets no cluster (`3.3`):** antes do deploy funcional com banco de dados, criar os Secrets `kube-news-db` (em `kube-news-dev`) e `fake-shop-db` (em `fake-shop-dev`) com as chaves `username` e `password`.
5. **Credenciais hardcoded nos repositórios de origem (não copiadas para os manifests):**
   - `kube-news/src/models/post.js` (linha 10): fallback de senha `DB_PASSWORD` em texto puro.
   - `fake-shop/src/index.py` (linhas 16 e 24): `app.secret_key` e fallback de `DB_PASSWORD` em texto puro.

---

## Uso do Script e Relatório Trivy

Aplicar ou remover os manifests no cluster:

```bash
./scripts/manifests.sh apply            # aplica kube-news e fake-shop
./scripts/manifests.sh apply kube-news  # aplica apenas kube-news
./scripts/manifests.sh delete           # remove kube-news e fake-shop
./scripts/manifests.sh delete fake-shop # remove apenas fake-shop
```

Gerar o relatório do Trivy para o PR:

```bash
trivy config manifests/ > trivy-report.txt
```

# Conferência de Manifests — `nyx-api` (namespace `nyx-prod`)

**Padrão aplicado:** Padrão de Manifests da Metacortex (modo Conferência)
**Fonte das regras:** `pattern_metacortex.md` (revisão 29/07/2026)
**Data da análise:** 18/12/2026
**Ferramentas:** `trivy config` (v0.77.0) + `check_manifests.py`
**Escopo:** manifest único contendo `Deployment/NyxAPI` e `Service/nyx-api`
**Código do projeto:** não informado — itens dependentes do código ficam como `a confirmar`

---

## Estado final: `REPROVADO`

| Métrica | Quantidade |
|---|---|
| Bloqueios (`proibido` + `obrigatorio`) | 17 (script) + achados Trivy com regra correspondente (ver seção 2) |
| Avisos (`recomendado`) | 3 |
| Itens `a confirmar` | 5 |

---

## 1. Manifest analisado (resumo)

```yaml
# Deployment/NyxAPI — namespace nyx-prod
metadata.name: NyxAPI
metadata.labels: { app: nyxapi }
spec.replicas: 1
spec.selector.matchLabels: { app: nyxapi }
template.labels: { app: nyxapi }
container: api
  image: registry.metacortex.io/nyx/api:latest
  containerPort: 8080
  env: DATABASE_URL (valor em texto puro — redigido neste relatório)

# Service/nyx-api — namespace nyx-prod
metadata.labels: (ausentes)
spec.selector: { app: nyx-api }
ports: 80 -> 8080
```

---

## 2. Violações consolidadas (Trivy + Script)

| Regra | Severidade | Fonte | Objeto | Detalhe |
|---|---|---|---|---|
| **1.1** Nome em kebab-case | Obrigatório | Script | `Deployment/NyxAPI` | `metadata.name` = `NyxAPI`; deve ser algo como `nyx-api`. |
| **1.3** 4 rótulos obrigatórios | Obrigatório | Script | `Deployment/NyxAPI` | Ausentes: `app.kubernetes.io/name`, `app.kubernetes.io/instance` (deve ser `nyx-prod`), `app.kubernetes.io/part-of`, `app.kubernetes.io/managed-by` (`platform`, `argocd` ou `helm`). O rótulo `app:` não substitui os quatro. |
| **1.3** 4 rótulos obrigatórios | Obrigatório | Script | `Service/nyx-api` | Os mesmos 4 rótulos ausentes em `metadata.labels`. |
| **1.4** Seletor casa com pod | Obrigatório | Script | `Service/nyx-api` | `spec.selector` = `{app: nyx-api}` não casa com nenhum pod no `nyx-prod` (o pod tem `app: nyxapi`). **O Service não roteia tráfego.** |
| **1.5** Anotação `owner` | Recomendado | Script | `Deployment/NyxAPI` | `metacortex.io/owner` ausente. |
| **1.5** Anotação `owner` | Recomendado | Script | `Service/nyx-api` | `metacortex.io/owner` ausente. |
| **2.1** `requests`/`limits` CPU e memória | Obrigatório | Trivy | `Deployment/NyxAPI` / `api` | Ausentes: `KSV-0011`, `KSV-0015`, `KSV-0016`, `KSV-0018`. |
| **2.2** Probes obrigatórias | Obrigatório | Script | `Deployment/NyxAPI` / `api` | `readinessProbe` e `livenessProbe` ausentes. |
| **2.3** `replicas >= 2` em `prod` | Obrigatório | Script | `Deployment/NyxAPI` | `replicas: 1` em `nyx-prod`. |
| **2.4** `RollingUpdate` em `prod` | Obrigatório | Script | `Deployment/NyxAPI` | `strategy` não declarada; exigido `RollingUpdate` com `maxUnavailable: 0` e `maxSurge: 1`. |
| **2.5** PDB em `prod` (`replicas >= 2`) | Obrigatório | — | `Deployment/NyxAPI` | **Passa a ser exigido** ao corrigir a 2.3 (não é reportado pelo script enquanto `replicas: 1`). |
| **3.1** Tag `:latest` proibida | **Proibido** | Trivy | `Deployment/NyxAPI` / `api` | Imagem `registry.metacortex.io/nyx/api:latest` (`KSV-0013`). |
| **3.2** `securityContext` completo | Obrigatório | Trivy + Script | `Deployment/NyxAPI` / `api` | Ausentes: `runAsNonRoot: true` (`KSV-0012`), `allowPrivilegeEscalation: false` (`KSV-0001`), `readOnlyRootFilesystem: true` (`KSV-0014`), `capabilities.drop: ["ALL"]` (`KSV-0003`, `KSV-0004`, `KSV-0106`), `runAsUser: 10001` (script; Trivy `KSV-0020`/`KSV-0021` exige `> 10000`). |
| **3.2** `securityContext` (complementar) | Obrigatório | Trivy | `Deployment/NyxAPI` | `securityContext` padrão no pod (`KSV-0118`, duas ocorrências: container e deployment). |
| **3.3** Segredo em texto puro | **Proibido** | Script | `Deployment/NyxAPI` / `api` | `DATABASE_URL` com usuário e senha em `env[].value`. Deve usar `valueFrom.secretKeyRef`. **Credencial exposta — rotacionar.** |
| **3.4** `automountServiceAccountToken: false` | Obrigatório | Script | `Deployment/NyxAPI` | Campo não declarado. |
| **3.5** ServiceAccount dedicada | Recomendado | Script | `Deployment/NyxAPI` | `serviceAccountName` ausente (usa `default`). |
| **3.7** Imagem de registry interno | Obrigatório | — | `Deployment/NyxAPI` | **Atendida** (`registry.metacortex.io/`). |

### Achados Trivy sem regra correspondente no padrão (informativos)

| ID | Severidade Trivy | Objeto | Descrição |
|---|---|---|---|
| `KSV-0021` | LOW | `Deployment/NyxAPI` | `runAsGroup` > 10000 não definido. |
| `KSV-0030` | LOW | `Deployment/NyxAPI` | `seccompProfile.type: RuntimeDefault` não definido. |
| `KSV-0104` | MEDIUM | `Deployment/NyxAPI` | Seccomp profile não especificado no container. |
| `KSV-0125` | MEDIUM | `Deployment/NyxAPI` | Imagem de registry não confiável segundo a política do Trivy (mesmo com `registry.metacortex.io`; revisar a política de registries confiáveis do Trivy). |

---

## 3. Itens `a confirmar` (dependem do código do projeto)

| Regra | Verificação pendente |
|---|---|
| **1.2** Namespace `<cliente>-<ambiente>` | Confirmar que `nyx` / `prod` estão coerentes com o projeto. |
| **2.2** Probes | Identificar rotas reais de `readinessProbe` e `livenessProbe` e confirmar a porta `8080`. `livenessProbe` não deve checar o banco de dados. |
| **2.6** `terminationGracePeriodSeconds` | Verificar se é worker de processamento longo e se trata `SIGTERM`. |
| **3.2** `emptyDir` para escrita | Verificar caminhos de escrita (logs, `/tmp`, cache, uploads) para montar `emptyDir` com `readOnlyRootFilesystem: true`. |
| **3.4** Uso da API do Kubernetes | Confirmar se a aplicação consome a API do Kubernetes; se não, `automountServiceAccountToken: false` é obrigatório. |

---

## 4. Alerta de segurança

- A `DATABASE_URL` contém **usuário e senha em texto puro** no manifest versionado. Considere a credencial **comprometida**: rotacione a senha do banco, mova-a para um `Secret` e referencie via `valueFrom.secretKeyRef`.
- Este relatório **não reproduz** a credencial; ela aparece aqui apenas como `<redigido>`.

---

## 5. Correções sugeridas (resumo)

1. Renomear `Deployment` para `nyx-api` e alinhar `containers[].name` ao `app.kubernetes.io/name`.
2. Adicionar os 4 rótulos obrigatórios em Deployment e Service (`instance: nyx-prod`).
3. Alinhar `Service.spec.selector` com os rótulos do pod (ex.: `app.kubernetes.io/name: nyx-api`).
4. Usar `replicas: 2` em `prod`, `strategy: RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) e criar `PodDisruptionBudget` com `minAvailable: 1`.
5. Trocar `:latest` por tag imutável ou digest `@sha256:...`.
6. Definir `securityContext` completo (`runAsNonRoot`, `runAsUser: 10001`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`, `seccompProfile: RuntimeDefault`) e `emptyDir` para caminhos de escrita.
7. Declarar `requests` e `limits` de CPU e memória (valores iniciais de referência: `100m/500m` e `128Mi/512Mi`, marcados como `a validar`).
8. Adicionar `readinessProbe` e `livenessProbe`.
9. Mover `DATABASE_URL` para `Secret` (`valueFrom.secretKeyRef`) e rotacionar a credencial.
10. Declarar `automountServiceAccountToken: false` e uma `ServiceAccount` dedicada.
11. Adicionar `metacortex.io/owner` (e `metacortex.io/runbook`, se houver) em Deployment e Service.

---

## 6. Comandos de referência

```bash
trivy config manifests/ > trivy-report.txt
python3 .cursor/skills/metacortex-manifests/scripts/check_manifests.py manifests/
```

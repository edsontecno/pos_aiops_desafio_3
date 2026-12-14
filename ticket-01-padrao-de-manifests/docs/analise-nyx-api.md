# Análise de Conformidade — Padrão de Manifests da Metacortex (`NyxAPI` / `nyx-api`)

- **Data da análise:** 14/12/2026
- **Estado final:** `REPROVADO`
- **Contagem:** **26 bloqueios** (2 `proibido`, 24 `obrigatorio`) | **3 avisos** (`recomendado`) | **6 itens `a confirmar`**
- **Ferramentas executadas:** `trivy config` + `check_manifests.py`
- **Projeto informado:** Não (regras dependentes do código-fonte marcadas como `a confirmar`)

---

## Tabela de Violações

| Regra | Severidade | Fonte | Arquivo / Objeto | Detalhe |
|---|---|---|---|---|
| **1.1** | `obrigatorio` | Script | `Deployment/NyxAPI` | `metadata.name` (`NyxAPI`) não está em kebab-case (`^[a-z0-9]+(-[a-z0-9]+)*$`). |
| **1.3** | `obrigatorio` | Script | `Deployment/NyxAPI` | Rótulo obrigatório ausente: `app.kubernetes.io/name`. |
| **1.3** | `obrigatorio` | Script | `Deployment/NyxAPI` | Rótulo obrigatório ausente: `app.kubernetes.io/instance` (deve ser igual a `nyx-prod`). |
| **1.3** | `obrigatorio` | Script | `Deployment/NyxAPI` | Rótulo obrigatório ausente: `app.kubernetes.io/part-of`. |
| **1.3** | `obrigatorio` | Script | `Deployment/NyxAPI` | Rótulo obrigatório ausente: `app.kubernetes.io/managed-by`. |
| **1.3** | `obrigatorio` | Script | `Service/nyx-api` | Rótulo obrigatório ausente: `app.kubernetes.io/name`. |
| **1.3** | `obrigatorio` | Script | `Service/nyx-api` | Rótulo obrigatório ausente: `app.kubernetes.io/instance` (deve ser igual a `nyx-prod`). |
| **1.3** | `obrigatorio` | Script | `Service/nyx-api` | Rótulo obrigatório ausente: `app.kubernetes.io/part-of`. |
| **1.3** | `obrigatorio` | Script | `Service/nyx-api` | Rótulo obrigatório ausente: `app.kubernetes.io/managed-by`. |
| **1.4** | `obrigatorio` | Script | `Service/nyx-api` | `spec.selector` (`app: nyx-api`) não casa com nenhum pod no namespace `nyx-prod` (o Deployment usa `app: nyxapi`). |
| **1.5** | `recomendado` | Script | `Deployment/NyxAPI` | Anotação recomendada ausente: `metacortex.io/owner` (e `metacortex.io/runbook`, quando existir). |
| **1.5** | `recomendado` | Script | `Service/nyx-api` | Anotação recomendada ausente: `metacortex.io/owner` (e `metacortex.io/runbook`, quando existir). |
| **2.1** | `obrigatorio` | Trivy (`KSV-0015`) | `Deployment/NyxAPI` (`container/api`) | `resources.requests.cpu` ausente. |
| **2.1** | `obrigatorio` | Trivy (`KSV-0011`) | `Deployment/NyxAPI` (`container/api`) | `resources.limits.cpu` ausente. |
| **2.1** | `obrigatorio` | Trivy (`KSV-0016`) | `Deployment/NyxAPI` (`container/api`) | `resources.requests.memory` ausente. |
| **2.1** | `obrigatorio` | Trivy (`KSV-0018`) | `Deployment/NyxAPI` (`container/api`) | `resources.limits.memory` ausente. |
| **2.2** | `obrigatorio` | Script | `Deployment/NyxAPI` (`container/api`) | `readinessProbe` ausente. |
| **2.2** | `obrigatorio` | Script | `Deployment/NyxAPI` (`container/api`) | `livenessProbe` ausente. |
| **2.3** | `obrigatorio` | Script | `Deployment/NyxAPI` | Em `prod`, `spec.replicas` (`1`) deve ser `>= 2`. |
| **2.4** | `obrigatorio` | Script | `Deployment/NyxAPI` | Em `prod`, `spec.strategy` deve ser `RollingUpdate` com `maxUnavailable: 0` e `maxSurge: 1`. |
| **3.1** | `proibido` | Trivy (`KSV-0013`) | `Deployment/NyxAPI` (`container/api`) | Imagem usa tag `:latest` (`registry.metacortex.io/nyx/api:latest`); utilize tag imutável ou digest `@sha256:...`. |
| **3.2** | `obrigatorio` | Trivy (`KSV-0012`) | `Deployment/NyxAPI` (`container/api`) | `securityContext.runAsNonRoot` não está definido como `true`. |
| **3.2** | `obrigatorio` | Script + Trivy (`KSV-0020`) | `Deployment/NyxAPI` (`container/api`) | `securityContext.runAsUser` ausente; deve ser exatamente `10001`. |
| **3.2** | `obrigatorio` | Trivy (`KSV-0001`) | `Deployment/NyxAPI` (`container/api`) | `securityContext.allowPrivilegeEscalation` não está definido como `false`. |
| **3.2** | `obrigatorio` | Trivy (`KSV-0014`) | `Deployment/NyxAPI` (`container/api`) | `securityContext.readOnlyRootFilesystem` não está definido como `true`. |
| **3.2** | `obrigatorio` | Trivy (`KSV-0003`, `KSV-0004`) | `Deployment/NyxAPI` (`container/api`) | `securityContext.capabilities.drop` não inclui `["ALL"]`. |
| **3.3** | `proibido` | Script | `Deployment/NyxAPI` (`container/api`) | Variável `DATABASE_URL` com credencial em texto puro; utilize `valueFrom.secretKeyRef` (e rotacione a credencial exposta). |
| **3.4** | `obrigatorio` | Script | `Deployment/NyxAPI` | `automountServiceAccountToken` deve ser `false`. |
| **3.5** | `recomendado` | Script | `Deployment/NyxAPI` | `serviceAccountName` ausente ou `default`; declare uma `ServiceAccount` dedicada. |

### Observações adicionais

- **Regra 2.5 (`PodDisruptionBudget` em `prod`):** não foi disparada automaticamente porque `spec.replicas` está em `1` (violando `2.3`). Ao corrigir `spec.replicas` para `>= 2` em `nyx-prod`, será **obrigatório** adicionar um `PodDisruptionBudget` no mesmo namespace com `minAvailable >= 1` (ou `maxUnavailable` definido) casando com os rótulos do pod.
- **Regra 1.6 (`containers[].name`):** só poderá ser validada após a inclusão do rótulo `app.kubernetes.io/name` (regra `1.3`), devendo o nome do container coincidir com ele.
- **Regras atendidas:** `1.2` (formato do namespace `nyx-prod`), `3.6` (sem `hostNetwork`, `hostPID` ou `privileged`) e `3.7` (registry interno `registry.metacortex.io/`).

---

## Itens `a confirmar` (dependem do código-fonte do projeto)

Como o caminho do projeto não foi informado, as regras abaixo não puderam ser verificadas contra o código da aplicação:

1. **Regra 1.2 (Coerência cliente/ambiente):** confirmar se `nyx-prod` corresponde de fato ao cliente e ambiente pretendidos para o projeto.
2. **Regra 2.2 (Endpoints de saúde):** confirmar no código quais rotas existem para `readinessProbe` e `livenessProbe`, garantindo que sejam distintas quando aplicável e que `livenessProbe` não cheque banco de dados.
3. **Regra 2.6 (`terminationGracePeriodSeconds`):** confirmar se a aplicação possui processamento longo / worker que trata `SIGTERM` e requer tempo acima do padrão de 30s.
4. **Regra 3.2 (Escrita em disco):** confirmar se a aplicação escreve em disco (logs, `/tmp`, cache, uploads) para montar volumes `emptyDir` compatíveis com `readOnlyRootFilesystem: true`.
5. **Regra 3.3 (Contexto de segredos):** revisar no código se existem outras variáveis sensíveis que precisem ser movidas para `valueFrom.secretKeyRef`.
6. **Regra 3.4 (Uso da API do Kubernetes):** confirmar no código que a aplicação não consome a API do Kubernetes, validando `automountServiceAccountToken: false`.

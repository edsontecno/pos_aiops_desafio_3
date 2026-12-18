# Manifests — kube-news (acme-dev)

Manifests Kubernetes do componente `kube-news`, gerados segundo o Padrão de Manifests da Metacortex (revisão de `29/07/2026`).

**Data de geração e validação:** `18/12/2026`  
**Estado final:** `COM PENDÊNCIAS` (ver seção "Pendências" abaixo)

| Item | Valor |
|---|---|
| Cliente (`part-of`) | `acme` |
| Ambiente | `dev` |
| Namespace | `acme-dev` |
| Componente | `kube-news` |
| Imagem | `registry.metacortex.io/acme/kube-news:1.0.0` |
| Dono (`metacortex.io/owner`) | `metacortex/owner` |
| Gerenciado por | `platform` |

## Arquivos

| Arquivo | Objeto |
|---|---|
| `serviceaccount.yaml` | ServiceAccount `kube-news` |
| `deployment.yaml` | Deployment `kube-news` |
| `service.yaml` | Service `kube-news` (porta 80 → 8080) |

`PodDisruptionBudget` não foi gerado: a regra 2.5 se aplica apenas a `prod` com `replicas >= 2`.

## Conformidade regra por regra

| Regra | Situação | Evidência (arquivo e campo) |
|---|---|---|
| 1.1 Nome em kebab-case | atendida | `metadata.name: kube-news` em todos os objetos |
| 1.2 Namespace `<cliente>-<ambiente>` | atendida | `metadata.namespace: acme-dev` |
| 1.3 Quatro rótulos obrigatórios | atendida | `app.kubernetes.io/{name,instance,part-of,managed-by}` em todos os objetos; `instance == acme-dev` |
| 1.4 Seletor casa com o pod | atendida | `deployment.yaml` `spec.selector.matchLabels` ⊂ `spec.template.metadata.labels`; `service.yaml` `spec.selector` casa com o pod |
| 1.5 Anotações `owner` e `runbook` | a confirmar | `metacortex.io/owner` presente; `metacortex.io/runbook` não informado (ver pendências) |
| 1.6 Nome do container = `app.kubernetes.io/name` | atendida | `deployment.yaml` `containers[0].name: kube-news` |
| 2.1 `requests` e `limits` CPU/memória | atendida | `deployment.yaml` `resources` (`100m/500m`, `128Mi/512Mi`) — valores **a validar** em regime |
| 2.2 `readinessProbe` e `livenessProbe` | atendida | Readiness `GET /ready`; liveness `GET /health` (porta `http`, `8080`). Origem: `src/server.js` (porta `8080`) e `src/system-life.js` (`/ready` e `/health`; `/health` não consulta o banco de dados) |
| 2.3 `replicas >= 2` em `prod` | não se aplica | Ambiente `dev`; `replicas: 1` |
| 2.4 `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) | atendida | `deployment.yaml` `spec.strategy` |
| 2.5 `PodDisruptionBudget` em `prod` | não se aplica | Ambiente `dev` |
| 2.6 `terminationGracePeriodSeconds` | atendida | Origem: `src/server.js` é servidor web Express sem processamento longo de worker; o padrão de 30s é adequado |
| 3.1 Sem `:latest` | atendida | Tag imutável `1.0.0` |
| 3.2 `securityContext` completo | atendida | Pod e container: `runAsNonRoot: true`, `runAsUser: 10001`, `runAsGroup: 10001`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: [ALL]`, `seccompProfile: RuntimeDefault` |
| 3.2 Caminhos de escrita → `emptyDir` | atendida | Origem: `src/` não grava arquivos em disco (sem uso de `fs`/escrita); logs vão para `stdout` e views EJS são apenas lidas |
| 3.3 Segredo fora de texto puro | atendida | `DB_USERNAME` e `DB_PASSWORD` via `valueFrom.secretKeyRef` (Secret `kube-news-db`) |
| 3.4 `automountServiceAccountToken: false` | atendida | `serviceaccount.yaml` e `deployment.yaml` `spec.template.spec`. Origem: `src/package.json` sem cliente Kubernetes |
| 3.5 ServiceAccount dedicada | atendida | `deployment.yaml` `serviceAccountName: kube-news` apontando para `serviceaccount.yaml` |
| 3.6 `hostNetwork`, `hostPID`, `privileged` | atendida | Trivy sem achados (`KSV-0009`, `KSV-0010`, `KSV-0017`) |
| 3.7 Imagem de `registry.metacortex.io` | atendida | `deployment.yaml` `image: registry.metacortex.io/acme/kube-news:1.0.0` |

## Checagens executadas em 18/12/2026

Comando para gerar o relatório do Trivy para o PR:

```bash
trivy config manifests/ > trivy-report.txt
```

Resultados da validação:
- **Script (`check_manifests.py`):** `APROVADO` (`bloqueios=0`, `avisos=0`).
- **Trivy (`trivy config manifests/`):** 1 achado restante, `KSV-0125` (`MEDIUM` — imagem de registry não confiável). Trata-se de **falso positivo**, pois a regra 3.7 exige `registry.metacortex.io`, que não faz parte da lista padrão de registries do Trivy.

## Pendências

1. **`DB_HOST` (`a confirmar`):** `src/models/post.js` usa `localhost` como padrão, que não funciona dentro do cluster. Substituir `a-confirmar-host-do-banco` pelo host real do PostgreSQL em `acme-dev`.
2. **Secret `kube-news-db` (`a confirmar`):** deve existir previamente no namespace `acme-dev` com as chaves `DB_USERNAME` e `DB_PASSWORD`.
3. **Credenciais hardcoded no projeto (achado de segurança):** `src/models/post.js` e `README.md` do projeto contêm senha padrão em texto puro (`DB_PASSWORD`). Ela **não foi copiada** para os manifests; recomenda-se removê-la do código e rotacionar a credencial.
4. **`DB_SSL_REQUIRE` (`a confirmar`):** mantido como `"false"` (padrão de `src/models/post.js`). Confirmar se o banco em `acme-dev` exige SSL.
5. **Runbook (`a confirmar`):** URL de `metacortex.io/runbook` não informada (regra 1.5, recomendada).
6. **Owner (`a confirmar`):** `metacortex/owner` mantido conforme manifests anteriores; confirmar se corresponde ao time responsável.
7. **Requests e limits (`a validar`):** valores iniciais de referência (`100m/500m`, `128Mi/512Mi`) devem ser validados após medição em regime.
8. **Imagem (`a confirmar`):** o repositório `kube-news` não possui `Dockerfile`. Confirmar que `registry.metacortex.io/acme/kube-news:1.0.0` existe e foi construída para porta `8080` e usuário `10001`.
9. **Endpoints de caos (observação):** `src/system-life.js` expõe `PUT /unhealth` e `PUT /unreadyfor/:seconds` sem autenticação; recomenda-se restringi-los antes de promover para `stg`/`prod`.

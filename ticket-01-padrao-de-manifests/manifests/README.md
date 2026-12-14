# Manifests — kube-news (acme-dev)

Manifests Kubernetes do componente `kube-news`, gerados segundo o Padrão de Manifests da Metacortex.

**Estado final: `COM PENDÊNCIAS`** (ver seção "Pendências" abaixo)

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
| 1.5 Anotações `owner` e `runbook` | atendida parcialmente | `metacortex.io/owner` presente; `runbook` **a confirmar** (ver pendências) |
| 1.6 Nome do container = `app.kubernetes.io/name` | atendida | `containers[0].name: kube-news` |
| 2.1 `requests` e `limits` CPU/memória | atendida | `deployment.yaml` `resources` — valores **a validar** em regime |
| 2.2 `readinessProbe` e `livenessProbe` | atendida | Readiness `GET /ready`; liveness `GET /health` (porta `http`, 8080). Código: `src/system-life.js` define `/ready` e `/health`; `/health` não consulta o banco, então não há cascata de reinícios por falha de banco |
| 2.3 `replicas >= 2` em `prod` | não se aplica | Ambiente `dev`; `replicas: 1` |
| 2.4 `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) | atendida | `deployment.yaml` `spec.strategy` (aplicada também em `dev`, sem custo) |
| 2.5 `PodDisruptionBudget` em `prod` | não se aplica | Ambiente `dev` |
| 2.6 `terminationGracePeriodSeconds` | atendida (justificada) | Código: `src/server.js` é um servidor web sem processamento longo nem worker; o default de 30s é suficiente |
| 3.1 Sem `:latest` | atendida | Tag `1.0.0` |
| 3.2 `securityContext` completo | atendida | Pod e container: `runAsNonRoot: true`, `runAsUser: 10001`, `runAsGroup: 10001`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: [ALL]`, `seccompProfile: RuntimeDefault` |
| 3.2 Caminhos de escrita → `emptyDir` | não necessário | Código: `src/` não grava arquivos em disco (nenhum `fs`/`writeFile`); logs vão para stdout. Views EJS são lidas, não escritas |
| 3.3 Segredo fora de texto puro | atendida | `DB_USERNAME` e `DB_PASSWORD` apenas via `valueFrom.secretKeyRef` (Secret `kube-news-db`) |
| 3.4 `automountServiceAccountToken: false` | atendida | Na ServiceAccount e no `spec.template.spec`. Código: nenhuma dependência de cliente Kubernetes em `src/package.json` |
| 3.5 ServiceAccount dedicada | atendida | `serviceAccountName: kube-news` |
| 3.6 `hostNetwork`, `hostPID`, `privileged` | atendida | Trivy sem achados |
| 3.7 Imagem de `registry.metacortex.io` | atendida | `image: registry.metacortex.io/acme/kube-news:1.0.0` |

## Checagens executadas

```bash
trivy config manifests/ > trivy-report.txt
python3 <skill_dir>/scripts/check_manifests.py manifests/
```

- **Script (`check_manifests.py`):** `APROVADO` (bloqueios = 0, avisos = 0).
- **Trivy 0.77.0:** 1 achado restante, `KSV-0125` (MEDIUM), "imagem de registry não confiável". É **falso positivo**: a regra 3.7 exige `registry.metacortex.io`, mas a lista padrão de registries confiáveis do Trivy não inclui esse domínio. Nenhuma exceção foi criada; se o time de plataforma quiser silenciar, a configuração deve ser feita no `trivy.yaml` do pipeline, com aprovação registrada no PR.

## Pendências

1. **`DB_HOST` (`a confirmar`):** o projeto usa `localhost` como padrão, que não funciona dentro do cluster. O manifest traz o placeholder `a-confirmar-host-do-banco`, que precisa ser substituído pelo host real do banco no `acme-dev`.
2. **Secret `kube-news-db` (`a confirmar`):** precisa existir no namespace `acme-dev` com as chaves `DB_USERNAME` e `DB_PASSWORD`. Ela não é gerada aqui, porque valores de credenciais não entram nos manifests nem no Git.
3. **Credenciais padrão no projeto (achado de segurança):** `src/models/post.js` e o `README.md` do projeto trazem uma senha padrão de banco hardcoded. Ela **não foi copiada** para os manifests. Recomenda-se removê-la do código, trocar a credencial e tratá-la como exposta.
4. **`DB_SSL_REQUIRE` (`a confirmar`):** definido como `"false"` (padrão do projeto). Confirmar para `acme-dev`.
5. **Runbook (`a confirmar`):** URL de `metacortex.io/runbook` não informada (regra 1.5, recomendada).
6. **Owner (`a confirmar`):** o valor `metacortex/owner` foi usado como informado. Confirmar se é o identificador correto do time.
7. **Requests e limits (`a validar`):** valores de referência (`100m/500m`, `128Mi/512Mi`) até medição em regime.
8. **Imagem (`a confirmar`):** o repositório não tem `Dockerfile`. Confirmar que `registry.metacortex.io/acme/kube-news:1.0.0` existe e que a porta 8080 e o usuário `10001` batem com a imagem construída.
9. **Endpoints de caos (observação, fora do padrão):** `src/system-life.js` expõe `PUT /unhealth` e `PUT /unreadyfor/:seconds` sem autenticação. Ficam acessíveis pelo Service. Recomenda-se bloqueá-los antes de qualquer uso fora de `dev`.

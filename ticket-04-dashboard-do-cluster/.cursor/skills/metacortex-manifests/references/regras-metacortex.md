# Catálogo Curado de Regras — Padrão de Manifests da Metacortex

**Fonte:** `pattern_metacortex.md` (última revisão: 2026-07-29)
**Verificação Trivy:** v0.77.0 em 2026-12-14 (`trivy config`)

## Sumário

1. [Matriz de Cobertura (Trivy × Script × Instrução)](#1-matriz-de-cobertura)
2. [Bloco 1 — Identidade e Nomenclatura](#2-bloco-1--identidade-e-nomenclatura)
3. [Bloco 2 — Resiliência](#3-bloco-2--resiliência)
4. [Bloco 3 — Segurança](#4-bloco-3--segurança)
5. [Exceções e Supressões](#5-exceções-e-supressões)
6. [Decisões de Interpretação](#6-decisões-de-interpretação)
7. [Curadoria: O que Ficou de Fora](#7-curadoria-o-que-ficou-de-fora)

---

## 1. Matriz de Cobertura

| Regra | Severidade | Trivy (`trivy config`) | Script (`check_manifests.py`) | Instrução (lê o projeto) |
|---|---|---|---|---|
| **1.1** Nome em kebab-case | Obrigatório | — | Sim | — |
| **1.2** Namespace `<cliente>-<ambiente>` | Obrigatório | — | Sim (formato) | Sim (coerência com projeto) |
| **1.3** 4 rótulos obrigatórios | Obrigatório | — | Sim (presença, `instance==ns`, `managed-by`) | — |
| **1.4** Seletor casa com pod | Obrigatório | — | Sim (cross-object) | — |
| **1.5** Anotações `owner` e `runbook` | Recomendado | — | Sim (aviso) | — |
| **1.6** Nome do container = `app.kubernetes.io/name` | Recomendado | — | Sim (aviso) | — |
| **2.1** `requests` e `limits` de CPU/memória | Obrigatório | `KSV-0011`, `KSV-0015`, `KSV-0016`, `KSV-0018` | Não reimplementa | — |
| **2.2** `readinessProbe` e `livenessProbe` | Obrigatório | — | Sim (presença) | Sim (endpoints reais e distintos) |
| **2.3** `replicas >= 2` em `prod` | Obrigatório | — | Sim | — |
| **2.4** `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) em `prod` | Obrigatório | — | Sim | — |
| **2.5** `PodDisruptionBudget` em `prod` (`replicas >= 2`) | **Obrigatório** (Decisão D) | — | Sim (cross-object) | — |
| **2.6** `terminationGracePeriodSeconds` | Recomendado | — | — | Sim (workers / `SIGTERM`) |
| **3.1** Tag `:latest` proibida | Proibido | `KSV-0013` | Só imagem sem tag/digest | — |
| **3.2** `securityContext` obrigatório | Obrigatório | `KSV-0001`, `KSV-0003`, `KSV-0004`, `KSV-0012`, `KSV-0014` | Só `runAsUser == 10001` | Sim (`emptyDir` para escrita) |
| **3.3** Segredo em texto puro proibido | Proibido | — (`trivy config` não pega) | Sim (heurística) | Sim (revisão de contexto) |
| **3.4** `automountServiceAccountToken: false` | Obrigatório | — (`trivy config` não pega) | Sim (campo) | Sim (app usa API K8s?) |
| **3.5** ServiceAccount dedicada | Recomendado | — (`trivy config` não pega) | Sim (cross-object, aviso) | — |
| **3.6** `hostNetwork`, `hostPID`, `privileged` | Proibido | `KSV-0009`, `KSV-0010`, `KSV-0017` | Só bloqueio de `.trivyignore` | — |
| **3.7** Imagem só de `registry.metacortex.io` | Obrigatório | — | Sim | — |

---

## 2. Bloco 1 — Identidade e Nomenclatura

- **1.1 Nome de recurso em kebab-case (obrigatório):** `metadata.name` deve casar com `^[a-z0-9]+(-[a-z0-9]+)*$` (minúsculo, sem camelCase, underscore ou ponto).
- **1.2 Namespace `<cliente>-<ambiente>` (obrigatório):** `metadata.namespace` obrigatório no formato `<cliente>-<ambiente>`, onde `<ambiente>` ∈ `{dev, stg, prod}`.
- **1.3 Rótulos obrigatórios em todo objeto (obrigatório):** todo objeto deve declarar em `metadata.labels`:
  - `app.kubernetes.io/name`: nome do componente
  - `app.kubernetes.io/instance`: igual ao `metadata.namespace` (Decisão A)
  - `app.kubernetes.io/part-of`: produto/cliente
  - `app.kubernetes.io/managed-by`: um de `platform`, `argocd`, `helm`
  - O rótulo curto `app:` sozinho não substitui os quatro.
- **1.4 Seletor casa com os rótulos do pod (obrigatório):**
  - `Deployment.spec.selector.matchLabels` deve ser subconjunto exato de `Deployment.spec.template.metadata.labels`.
  - `Service.spec.selector` deve casar com os rótulos de `spec.template.metadata.labels` de ao menos um workload no mesmo namespace dentro do diretório.
- **1.5 Anotação de dono (recomendado):** `metacortex.io/owner` (time responsável) e `metacortex.io/runbook` (URL do procedimento de plantão, quando existir).
- **1.6 Nome de container igual ao componente (recomendado):** `containers[].name` deve ser igual a `metadata.labels["app.kubernetes.io/name"]` (Decisão B). Evitar `app`, `main`, `container`.

---

## 3. Bloco 2 — Resiliência

- **2.1 `requests` e `limits` obrigatórios (obrigatório):** todo container declara `requests` e `limits` de CPU e memória. **Coberto pelo Trivy** (`KSV-0011`, `KSV-0015`, `KSV-0016`, `KSV-0018`).
- **2.2 `readinessProbe` e `livenessProbe` obrigatórias (obrigatório):**
  - **Script:** verifica presença das duas probes em todo container de workload.
  - **Instrução:** lê o código do projeto para confirmar que os endpoints existem de fato na aplicação e que `livenessProbe` não aponta para um endpoint que checa banco de dados (evita cascata de reinícios).
- **2.3 `replicas >= 2` em `prod` (obrigatório):** quando o namespace termina em `-prod`, `spec.replicas` deve ser `>= 2`. Em `dev` e `stg`, `1` é aceitável.
- **2.4 Estratégia de atualização em `prod` (obrigatório em `prod`):** `spec.strategy.type: RollingUpdate`, `maxUnavailable: 0`, `maxSurge: 1`.
- **2.5 `PodDisruptionBudget` em `prod` (obrigatório — Decisão D):** todo workload em `prod` com `replicas >= 2` deve ter um `PodDisruptionBudget` no mesmo namespace cujo `spec.selector.matchLabels` case com os rótulos do pod e com `minAvailable >= 1` (ou `maxUnavailable` definido).
- **2.6 `terminationGracePeriodSeconds` (recomendado — instrução):** avaliar no código do projeto se é worker com processamento longo e se trata `SIGTERM`. Se sim, declarar tempo adequado acima do padrão de 30s.

---

## 4. Bloco 3 — Segurança

- **3.1 Tag `:latest` proibida (proibido):** imagem sempre em tag imutável ou digest (`@sha256:...`). **Trivy cobre `:latest` (`KSV-0013`)**; script cobre ausência de tag/digest (que equivale a `:latest`).
- **3.2 `securityContext` obrigatório (obrigatório):**
  - `runAsNonRoot: true`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]` → **cobertos pelo Trivy** (`KSV-0001`, `KSV-0003`, `KSV-0004`, `KSV-0012`, `KSV-0014`).
  - `runAsUser: 10001` exato (Decisão C) → **verificado pelo script** (Trivy só checa `<= 10000`).
  - Caminhos onde a aplicação escreve em disco → **instrução** (verificar no projeto e exigir `emptyDir` montado).
- **3.3 Segredo em texto puro proibido (proibido):** nenhum valor sensível em `env[].value`, `ConfigMap.data` ou comentário. Sempre `valueFrom.secretKeyRef`. Verificado por heurística no script + revisão de contexto por instrução.
- **3.4 `automountServiceAccountToken: false` (obrigatório):** deve ser `false` no `spec.template.spec` (ou na `ServiceAccount`) quando a aplicação não fala com a API do Kubernetes. **Script** verifica o campo; **instrução** verifica no código se a aplicação usa a API do Kubernetes.
- **3.5 ServiceAccount dedicada (recomendado):** não usar `default`; declarar `serviceAccountName` apontando para uma `ServiceAccount` existente no diretório.
- **3.6 `hostNetwork`, `hostPID` e `privileged` proibidos (proibido):** sem exceção para workload de cliente. **Cobertos pelo Trivy** (`KSV-0009`, `KSV-0010`, `KSV-0017`).
- **3.7 Imagem só de registry interno (obrigatório):** toda imagem deve começar com `registry.metacortex.io/`.

---

## 5. Exceções e Supressões

- **Obrigatório:** exceção exige aprovação escrita de Segurança & Compliance no PR com prazo de validade (fora do escopo da checagem automatizada).
- **Recomendado:** exceção exige justificativa escrita no PR (no modo Escrita, registrada no `README.md` de conformidade).
- **Proibido:** não existe exceção para workload de cliente. Um `.trivyignore` no diretório não pode suprimir IDs de regras proibidas (`KSV-0009`, `KSV-0010`, `KSV-0013`, `KSV-0017`).

---

## 6. Decisões de Interpretação

- **Decisão A (1.3):** `app.kubernetes.io/instance` deve ser igual a `metadata.namespace`.
- **Decisão B (1.6):** nome do container deve ser igual a `metadata.labels["app.kubernetes.io/name"]`.
- **Decisão C (3.2):** `runAsUser` deve ser exatamente `10001`.
- **Decisão D (2.5):** `PodDisruptionBudget` em `prod` com `replicas >= 2` é **obrigatório** (bloqueio), prevalecendo o texto da regra sobre o título "recomendado" no wiki original.

---

## 7. Curadoria: O que Ficou de Fora

| Item do documento original | Motivo da exclusão |
|---|---|
| **Seção "Seu primeiro PR" (`nyx-api`)** | É um enunciado de tarefa específica, não uma regra do padrão. A skill é genérica para qualquer projeto. |
| **Bloco 4 — Vocabulário e conceitos (4.1 a 4.8)** | Material didático de onboarding sobre Kubernetes; não impõe regras verificáveis. |
| **4.5 `port` vs `targetPort`** | Explicação conceitual no bloco de vocabulário; não é regra do padrão. |
| **Regra de bolso de 2.1 (`limits` entre 1,5x e 2x do consumo)** | Exige métrica de consumo observado em produção, dado inexistente nos manifests ou no código. No modo Escrita, `requests`/`limits` iniciais saem marcados como "a validar". |
| **Seção "Histórico"** | Changelog do wiki. Apenas a data da última revisão (`2026-07-29`) é mantida no cabeçalho. |

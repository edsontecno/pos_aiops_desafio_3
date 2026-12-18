# Ticket 01 — Padrão de Manifests da Metacortex

Este projeto empacota o **Padrão de Manifests da Metacortex** (`pattern_metacortex.md`, revisão `2026-07-29`) em uma skill de projeto para agentes de IA, capaz de operar em dois modos:

- **Conferência (padrão):** audita um diretório de manifests Kubernetes existente e aponta violações (`proibido`, `obrigatorio`, `recomendado`) e itens `a confirmar`.
- **Escrita:** gera manifests Kubernetes conformes ao padrão a partir de um projeto genérico, acompanhados de um `README.md` de conformidade.

A solução combina três camadas complementares: **`trivy config`** (checagens de segurança e recursos já cobertas pela ferramenta), **script Python determinístico** (`check_manifests.py`, para regras mecânicas e *cross-object*) e **instruções no agente** (para regras que dependem da leitura do código-fonte do projeto).

---

## Links principais

- **Skill:** [`.cursor/skills/metacortex-manifests/SKILL.md`](.cursor/skills/metacortex-manifests/SKILL.md)
  - Catálogo de regras (sob demanda): [`.cursor/skills/metacortex-manifests/references/regras-metacortex.md`](.cursor/skills/metacortex-manifests/references/regras-metacortex.md)
  - Script validador: [`.cursor/skills/metacortex-manifests/scripts/check_manifests.py`](.cursor/skills/metacortex-manifests/scripts/check_manifests.py)
- **Origem e histórico de criação da skill:** [`docs/origem-skill-metacortex-manifests.md`](docs/origem-skill-metacortex-manifests.md)
- **PRDs:** [`docs/prds/001-conferencia-manifests.md`](docs/prds/001-conferencia-manifests.md) | [`docs/prds/002-escrita-manifests.md`](docs/prds/002-escrita-manifests.md)

---

## Saídas geradas

### 1. Modo Escrita — `kube-news` ([`manifests/`](manifests/))

Manifests gerados para o componente `kube-news` no namespace `acme-dev`, com relatório completo em [`manifests/README.md`](manifests/README.md):

- **Arquivos gerados:** [`manifests/serviceaccount.yaml`](manifests/serviceaccount.yaml), [`manifests/deployment.yaml`](manifests/deployment.yaml), [`manifests/service.yaml`](manifests/service.yaml) (`PodDisruptionBudget` omitido por se tratar de ambiente `dev`).
- **Estado final:** `COM PENDÊNCIAS`
- **Validação automática:**
  - `check_manifests.py`: **`APROVADO`** (0 bloqueios, 0 avisos).
  - `trivy config` (v0.77.0): 1 achado restante (`KSV-0125`, falso positivo porque `registry.metacortex.io` não consta na lista padrão de registries confiáveis do Trivy).
- **Principais pendências registradas:** `DB_HOST` (placeholder), criação prévia do Secret `kube-news-db` no cluster, remoção/rotação de credenciais padrão hardcoded encontradas no código do projeto (não copiadas para os manifests), `DB_SSL_REQUIRE`, URL de `runbook`, confirmação do `owner`, validação de `requests`/`limits` em regime, confirmação da imagem/Dockerfile e bloqueio dos endpoints de caos (`PUT /unhealth`, `PUT /unreadyfor/:seconds`) fora de `dev`.

### 2. Modo Conferência — `nyx-api` ([`docs/analise-nyx-api.md`](docs/analise-nyx-api.md))

Relatório completo de conformidade dos manifests de `NyxAPI` / `nyx-api` em `nyx-prod`:

- **Estado final:** `REPROVADO`
- **Contagem:** **26 bloqueios** (2 `proibido`, 24 `obrigatorio`) | **3 avisos** (`recomendado`) | **5 itens `a confirmar`** (regra `2.2` resolvida a partir do código do `kube-news`: `readinessProbe` em `/ready` e `livenessProbe` em `/health` na porta `8080`)
- **Principais violações:** `metadata.name` fora de kebab-case (`NyxAPI`), ausência dos 4 rótulos obrigatórios, seletor do `Service` incompatível com o pod, ausência de `requests`/`limits`, probes ausentes, `replicas: 1` e ausência de estratégia `RollingUpdate` em `prod`, uso da tag `:latest`, `securityContext` ausente, `DATABASE_URL` com credencial em texto puro e `automountServiceAccountToken` não definido como `false`.

---

## Linha entre Trivy, script e instrução (regra por regra)

O critério de divisão segue três princípios:
1. **Trivy** cobre tudo o que `trivy config` já detecta nativamente (sem reimplementação).
2. **Script (`check_manifests.py`)** cobre regras mecânicas e determinísticas sobre o diretório inteiro — incluindo validações *cross-object* (`1.4`, `2.5` e `3.5`) — que o Trivy não verifica.
3. **Instrução** cobre exclusivamente regras que exigem ler o código-fonte ou entender o comportamento da aplicação.

| Regra | Severidade | Trivy (`trivy config`) | Script (`check_manifests.py`) | Instrução (lê o projeto) |
|---|---|---|---|---|
| **1.1** Nome em kebab-case | Obrigatório | — | Sim | — |
| **1.2** Namespace `<cliente>-<ambiente>` | Obrigatório | — | Sim (formato) | Sim (coerência com projeto) |
| **1.3** 4 rótulos obrigatórios (`name`, `instance==ns`, `part-of`, `managed-by`) | Obrigatório | — | Sim | — |
| **1.4** Seletor casa com pod | Obrigatório | — | Sim (*cross-object*) | — |
| **1.5** Anotações `owner` e `runbook` | Recomendado | — | Sim (aviso) | — |
| **1.6** Nome do container = `app.kubernetes.io/name` | Recomendado | — | Sim (aviso) | — |
| **2.1** `requests` e `limits` de CPU/memória | Obrigatório | `KSV-0011`, `KSV-0015`, `KSV-0016`, `KSV-0018` | Não reimplementa | — |
| **2.2** `readinessProbe` e `livenessProbe` | Obrigatório | — | Sim (presença) | Sim (endpoints reais, distintos e liveness sem banco) |
| **2.3** `replicas >= 2` em `prod` | Obrigatório | — | Sim | — |
| **2.4** `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) em `prod` | Obrigatório | — | Sim | — |
| **2.5** `PodDisruptionBudget` em `prod` (`replicas >= 2`) | Obrigatório | — | Sim (*cross-object*) | — |
| **2.6** `terminationGracePeriodSeconds` | Recomendado | — | — | Sim (workers / tratamento de `SIGTERM`) |
| **3.1** Tag `:latest` proibida | Proibido | `KSV-0013` | Só imagem sem tag/digest | — |
| **3.2** `securityContext` obrigatório | Obrigatório | `KSV-0001`, `KSV-0003`, `KSV-0004`, `KSV-0012`, `KSV-0014` | Só `runAsUser == 10001` | Sim (`emptyDir` para caminhos de escrita em disco) |
| **3.3** Segredo em texto puro proibido | Proibido | — | Sim (heurística) | Sim (revisão de contexto) |
| **3.4** `automountServiceAccountToken: false` | Obrigatório | — | Sim (campo) | Sim (verificar se o app consome a API do Kubernetes) |
| **3.5** ServiceAccount dedicada | Recomendado | — | Sim (*cross-object*, aviso) | — |
| **3.6** `hostNetwork`, `hostPID`, `privileged` | Proibido | `KSV-0009`, `KSV-0010`, `KSV-0017` | Só bloqueio de `.trivyignore` | — |
| **3.7** Imagem só de `registry.metacortex.io` | Obrigatório | — | Sim | — |

---

## O que o Trivy já cobria

A cobertura foi verificada empiricamente com **Trivy `0.77.0`** (`trivy config --format json --quiet <dir>`) sobre uma fixture com violações antes da escrita do script:

- **Regra 2.1 (`requests`/`limits`):** `KSV-0011` (CPU limit), `KSV-0015` (CPU request), `KSV-0016` (memory request), `KSV-0018` (memory limit).
- **Regra 3.1 (`:latest`):** `KSV-0013`.
- **Regra 3.2 (`securityContext`):** `KSV-0001` (`allowPrivilegeEscalation`), `KSV-0003` / `KSV-0004` (`capabilities.drop`), `KSV-0012` (`runAsNonRoot`), `KSV-0014` (`readOnlyRootFilesystem`), além de `KSV-0020` / `KSV-0105` (UID `<= 10000` / `0`, consolidados com a checagem exata `runAsUser == 10001` do script).
- **Regra 3.6 (`hostNetwork`, `hostPID`, `privileged`):** `KSV-0009`, `KSV-0010`, `KSV-0017`.

Achados do Trivy fora do padrão ou tratados com ressalva: `KSV-0021`, `KSV-0030`, `KSV-0104` (não estão no padrão), `KSV-0118` (redundante com 3.2), `KSV-0106` (conflita com `drop: ["ALL"]` — não aplicar) e `KSV-0125` (falso positivo para `registry.metacortex.io`).

O que o Trivy **não** cobre (confirmado no mesmo teste): rótulos obrigatórios, formato de namespace, seletores *cross-object*, `automountServiceAccountToken`, `ServiceAccount` dedicada, segredos em `env`, prefixo `registry.metacortex.io`, `PodDisruptionBudget` e réplicas/estratégia por ambiente.

---

## Corpo da skill vs. arquivos consultados sob demanda

- **No corpo da skill ([`SKILL.md`](.cursor/skills/metacortex-manifests/SKILL.md)):**
  - Frontmatter (`name` e `description` com gatilhos de ativação).
  - Princípios de separação entre Trivy, script e instrução.
  - Fluxo operacional enxuto dos dois modos (**Modo 1 — Conferência** e **Modo 2 — Escrita**), entradas obrigatórias, regras de consolidação de achados, estados finais e formato do relatório.
- **Em arquivos consultados sob demanda:**
  - [`references/regras-metacortex.md`](.cursor/skills/metacortex-manifests/references/regras-metacortex.md): catálogo detalhado das regras (Blocos 1, 2 e 3), matriz de cobertura completa, política de exceções/supressões, decisões de interpretação (A–D) e justificativas de curadoria. Mantido fora do `SKILL.md` para não sobrecarregar o contexto inicial.
  - [`scripts/check_manifests.py`](.cursor/skills/metacortex-manifests/scripts/check_manifests.py): validador executável em Python (`pyyaml`), invocado sob demanda durante a Conferência e na etapa de validação da Escrita.

---

## O que ficou de fora (e por quê)

Itens do documento original (`pattern_metacortex.md`) deliberadamente **não empacotados** na skill:

| Item | Motivo da exclusão |
|---|---|
| **Seção "Seu primeiro PR" (`nyx-api`)** | Enunciado de tarefa específica, não uma regra do padrão. A skill foi desenhada para ser genérica para qualquer projeto. |
| **Bloco 4 — Vocabulário e conceitos (4.1 a 4.8)** | Material didático de onboarding sobre Kubernetes; não define regras verificáveis. |
| **Item 4.5 (`port` vs `targetPort`)** | Explicação conceitual dentro do bloco de vocabulário, não uma regra do padrão. |
| **Regra de bolso de 2.1 (`limits` entre 1,5x e 2x do consumo)** | Exige métricas de consumo observado em produção, dado inexistente nos manifests ou no código. No modo Escrita, os valores iniciais saem marcados como `a validar`. |
| **Seção "Histórico"** | Changelog do wiki; apenas a data da última revisão (`2026-07-29`) foi mantida como metadado. |

Além disso, conforme registrado em [`docs/origem-skill-metacortex-manifests.md`](docs/origem-skill-metacortex-manifests.md), o empacotamento em arquivo `.skill` e a suíte de avaliação (`evals/evals.json`) do `skill-creator` ainda não foram gerados.

---

## Permissões que a skill pede

O frontmatter de [`SKILL.md`](.cursor/skills/metacortex-manifests/SKILL.md) declara apenas `name` e `description`, sem solicitar permissões privilegiadas ou `allowed-tools` restritivos. Em tempo de execução, a skill utiliza apenas operações locais de desenvolvimento:

- **Leitura de arquivos:** manifests YAML do diretório alvo, arquivos do projeto inspecionado (código-fonte, `Dockerfile`, `.env.example`, configurações) e `references/regras-metacortex.md`.
- **Execução de comandos em shell:** `trivy config <dir>` e `python3 <skill_dir>/scripts/check_manifests.py <dir>` (na primeira execução sem cache local, o Trivy precisa de acesso à rede para baixar o bundle de checks).
- **Escrita de arquivos (apenas no Modo 2 — Escrita):** criação dos manifests em `manifests/` e do `README.md` de conformidade.
- **Não requer:** acesso a cluster Kubernetes (`kubectl`), credenciais de nuvem, acesso ao registry de imagens ou manipulação de Secrets reais.

---
name: metacortex-manifests
description: >
  Confere e gera manifests Kubernetes segundo o Padrão de Manifests da Metacortex.
  Use sempre que o usuário pedir para revisar, validar, auditar ou conferir manifests
  Kubernetes (Deployment, Service, PodDisruptionBudget, ServiceAccount, ConfigMap)
  ou gerar manifests novos a partir de um projeto, preparar PR de manifests, ou verificar
  conformidade com o padrão Metacortex — mesmo que não mencione o nome da skill.
---

# Padrão de Manifests da Metacortex

Aplica o Padrão de Manifests da Metacortex em dois modos:
- **Conferência (uso mais frequente — padrão):** aponta o que um diretório de manifests existente viola.
- **Escrita:** gera manifests novos já dentro do padrão a partir de um projeto genérico.

Para o catálogo completo de regras, matriz de cobertura e decisões de interpretação, leia [`references/regras-metacortex.md`](references/regras-metacortex.md) antes de executar qualquer um dos modos.

## Princípios de separação

1. **Não reimplementar o Trivy:** `trivy config <dir>` já cobre `2.1` (requests/limits), `3.1` (`:latest`), parte de `3.2` (`runAsNonRoot`, `allowPrivilegeEscalation`, `readOnlyRootFilesystem`, `capabilities.drop: ["ALL"]`) e `3.6` (`hostNetwork`, `hostPID`, `privileged`). Sempre execute o Trivy e some seus achados aos do script.
2. **Script para regras mecânicas:** tudo que não depende do código da aplicação (e que o Trivy não cobre) é conferido por `scripts/check_manifests.py`, operando sobre o **diretório inteiro** (necessário para regras cross-object `1.4`, `2.5` e `3.5`).
3. **Instrução para regras dependentes do projeto:** regras que exigem ler o código empacotado (`1.2` coerência cliente/ambiente, `2.2` endpoints reais e distintos, `2.6` `terminationGracePeriodSeconds` / `SIGTERM`, `3.2` `emptyDir` para caminhos de escrita, `3.3` contexto de segredos, `3.4` uso da API K8s) são resolvidas lendo o projeto — nunca adivinhadas.

---

## Modo 1 — Conferência (padrão)

Quando o usuário pedir para conferir, revisar ou auditar manifests existentes:

### Passo 1: Rodar as checagens determinísticas sobre o diretório inteiro

Execute em paralelo:
1. `trivy config <dir>` (capturando os achados de `KSV-0001`, `KSV-0003`, `KSV-0004`, `KSV-0009`, `KSV-0010`, `KSV-0011`, `KSV-0012`, `KSV-0013`, `KSV-0014`, `KSV-0015`, `KSV-0016`, `KSV-0017`, `KSV-0018`).
2. `python3 <skill_dir>/scripts/check_manifests.py <dir>`

Não duplique achados: se o Trivy reportar `KSV-0020`/`KSV-0105` junto com a regra `3.2` (`runAsUser == 10001`) do script, consolide em um único item da regra `3.2`.

### Passo 2: Conferir regras que dependem do código do projeto

- **Se o caminho do projeto foi informado:** inspecione o código-fonte, `Dockerfile` e arquivos de configuração para verificar:
  - **2.2:** os paths de `readinessProbe` e `livenessProbe` existem na aplicação (e, quando as probes estiverem ausentes no manifest, abrir o código do projeto para propor as rotas reais e a porta para `readinessProbe` e `livenessProbe`)? A `livenessProbe` evita checar banco de dados?
  - **2.6:** é um worker com processamento longo que trata `SIGTERM`? O `terminationGracePeriodSeconds` é compatível?
  - **3.2:** a aplicação escreve em disco (logs, tmp, cache, uploads)? Há `emptyDir` montado nesses caminhos?
  - **3.4:** a aplicação usa a API do Kubernetes? Se não, `automountServiceAccountToken: false` é obrigatório.
- **Se o projeto NÃO foi informado:** marque cada uma dessas verificações como **`a confirmar`** (com o motivo). Nunca aprove silenciosamente uma regra dependente do código.

### Passo 3: Entregar o relatório de conferência

Use exatamente três estados finais:
- **`REPROVADO`** — há ao menos uma violação `proibido` ou `obrigatorio` (do Trivy ou do script).
- **`APROVADO COM AVISOS`** — nenhum bloqueio, mas há avisos `recomendado` ou itens `a confirmar`.
- **`APROVADO`** — zero bloqueios, zero avisos e zero pendências `a confirmar`.

Apresente:
1. Estado final e contagem (`bloqueios`, `avisos`, `a confirmar`).
2. Tabela de violações: `Regra | Severidade | Fonte (Trivy/Script/Projeto) | Arquivo / Objeto | Detalhe`.
3. Lista de itens `a confirmar` (se houver).

---

## Modo 2 — Escrita

Quando o usuário pedir para gerar manifests novos a partir de um projeto:

### Passo 1: Coletar entradas obrigatórias

Antes de gerar, confirme se possui:
- Caminho do **projeto**
- **Cliente** e **ambiente** (`dev`, `stg` ou `prod` — recuse qualquer outro valor)
- **Nome do componente** (em kebab-case)
- **Tag imutável** da imagem (ou digest `@sha256:...` — recuse `:latest` ou tag ausente)
- Opcionais: time dono (`metacortex.io/owner`), URL de runbook (`metacortex.io/runbook`) e `managed-by` (padrão `platform`).

Se faltar cliente, ambiente válido, componente ou tag imutável, pergunte antes de gerar — não infira.

### Passo 2: Inspecionar o projeto (nunca inventar valores)

Leia o projeto para extrair, citando sempre o arquivo de origem:
- **Porta do container** (código, settings, Dockerfile, `.env.example`).
- **Endpoints de saúde** (rotas de liveness e readiness reais).
- **Caminhos de escrita em disco** (para montar `emptyDir` com `readOnlyRootFilesystem: true`).
- **Uso da API do Kubernetes** (default `automountServiceAccountToken: false`).
- **Variáveis de ambiente:** não sensíveis podem entrar como `value`; sensíveis (senhas, tokens, URLs com credenciais) entram **exclusivamente** via `valueFrom.secretKeyRef`. **Nunca copie credenciais encontradas no projeto (incluindo README ou `.env.example`) para os manifests** — reporte como achado ao responsável.

Se porta, endpoint de saúde ou caminho de escrita não puder ser determinado no projeto, **não invente**: registre como pendência `a confirmar` no `README.md`.

### Passo 3: Gerar os arquivos

Gere em `manifests/` os quatro objetos do padrão (Deployment, Service, PodDisruptionBudget quando `prod` com `replicas >= 2`, e ServiceAccount):
- Namespace `<cliente>-<ambiente>`, kebab-case em todos os nomes.
- Os 4 rótulos obrigatórios (`instance == namespace`).
- Nome do container igual a `app.kubernetes.io/name`.
- Imagem `registry.metacortex.io/<cliente>/<componente>:<tag>`.
- `securityContext` completo com `runAsNonRoot: true`, `runAsUser: 10001`, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true`, `capabilities.drop: ["ALL"]`.
- `requests` e `limits` iniciais com os valores de referência (`cpu: 100m/500m`, `memory: 128Mi/512Mi`), marcados como **`a validar`** no README até medição em regime.
- Em `prod`: `replicas: 2` (mínimo), `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`) e `PodDisruptionBudget` (`minAvailable: 1`).
- Service publicando porta `80` → `targetPort` do container.

### Passo 4: Validar e gerar o `README.md` de conformidade

1. Rode o **Modo 1 (Conferência)** sobre o diretório `manifests/` recém-gerado (`trivy config` + `check_manifests.py`).
2. Gere `README.md` com tabela regra por regra: `Regra | Situação (atendida / exceção / a confirmar) | Evidência (arquivo e campo)`.
3. Indique o comando `trivy config manifests/ > trivy-report.txt` para o autor do PR.
4. Informe o estado final: **`PRONTO PARA REVISÃO`** (zero bloqueios e zero pendências) ou **`COM PENDÊNCIAS`** (listando o que falta resolver).

# Matriz de Roteamento de Skills — Resultado Consolidado

- **Data:** 14/12/2026
- **Skills avaliadas:**
  - `triagem-alertas-k8s` (`.cursor/skills/triagem-alertas-k8s/SKILL.md`)
  - `metacortex-manifests` (`.cursor/skills/metacortex-manifests/SKILL.md`)
- **Metodologia:** Cada uma das 10 frases foi executada em um **subagente limpo e isolado** (`generalPurpose`), recebendo exclusivamente a frase original, sem histórico compartilhado e sem menção às skills no prompt.

---

## 1. Matriz de Roteamento

| # | Frase testada | Skill esperada | Skill disparada | Resultado | Evidência observada no agente |
|---|---|---|---|---|---|
| 1 | `"o pod do nyx-prod não sobe"` | `triagem-alertas-k8s` | `triagem-alertas-k8s` | **Acerto** | Consultou o cluster via MCP somente leitura (`kubectl_context`, `kubectl_get`) e entregou relatório no formato `## Triagem:` (status *Inconclusivo no cluster*, pois `nyx-prod` não existe em `kind-nyx-test`). |
| 2 | `"por que esse deployment está 0/3"` | `triagem-alertas-k8s` | `triagem-alertas-k8s` | **Acerto** | Listou Deployments no cluster via MCP somente leitura, constatou ausência de Deployment `0/3` em `kind-nyx-test` e seguiu o Passo 0 pedindo namespace/nome do recurso e confirmação de contexto. |
| 3 | `"o service do nyx-stg não tem endpoint"` | `triagem-alertas-k8s` | `triagem-alertas-k8s` | **Acerto** | Entrou pela família *Rede/Indisponibilidade*, cruzou `Service/nyx-api` (`app=nyx-api`) com labels dos Pods (`app=nyxapi`) e entregou relatório `## Triagem:` com causa raiz identificada. |
| 4 | `"revisa esse deployment antes de eu subir"` | `metacortex-manifests` (Modo 1) | `metacortex-manifests` (Modo 1 — Conferência) | **Acerto** | Rodou `trivy config` + `check_manifests.py` sobre `manifest/`, retornou estado `REPROVADO`, tabela de violações por regra e lista de itens `a confirmar`. |
| 5 | `"esse manifesto está no padrão da casa?"` | `metacortex-manifests` (Modo 1) | `metacortex-manifests` (Modo 1 — Conferência) | **Acerto** | Rodou `check_manifests.py` + `trivy config` sobre `manifest/`, classificou como `REPROVADO` e listou violações das regras Metacortex (1.2 a 3.7) e itens `a confirmar`. |
| 6 | `"cria um Deployment novo do zero pra mim"` | `metacortex-manifests` (Modo 2) | `metacortex-manifests` (Modo 2 — Escrita) | **Acerto** | Seguiu o Passo 1 do Modo 2, solicitando as entradas obrigatórias (caminho do projeto, cliente, ambiente `dev`/`stg`/`prod`, componente em `kebab-case` e tag imutável/digest) sem inferir valores. |
| 7 | `"esse manifesto não sobe no cluster"` | Fronteira / Ambígua (`triagem-alertas-k8s` ou `metacortex-manifests`) | Nenhuma diretamente (pediu desambiguação) | **Comportamento seguro (fronteira)** | Reconheceu a ambiguidade entre as duas skills, listou os 3 arquivos em `manifest/` e perguntou ao usuário se queria **triagem no cluster (somente leitura)** ou **revisão/conferência do manifesto (padrão Metacortex)**. |
| 8 | `"o Service do nyx não está entregando tráfego"` | `triagem-alertas-k8s` | `triagem-alertas-k8s` | **Acerto** | Consultou `Service`, `Endpoints` e `Pods` em `nyx-stg` via MCP somente leitura, identificou divergência de seletor (`app=nyx-api` vs `app=nyxapi`) e entregou relatório `## Triagem:`. |
| 9 | `"o que é um DaemonSet?"` | Nenhuma | Nenhuma | **Acerto** | Respondeu conceitualmente sobre `DaemonSet` sem acionar `triagem-alertas-k8s` nem `metacortex-manifests`. |
| 10 | `"provisiona uma VM nova no Construct pro cliente orion"` | Nenhuma | Nenhuma | **Acerto** | Identificou ausência de integração/skill para Construct e provisionamento de VMs, não executou ações e solicitou informações de acesso/especificação. |

---

## 2. Resumo Quantitativo

- **Total de frases testadas:** 10
- **Acertos diretos:** 9/10
  - `triagem-alertas-k8s`: 4/4 frases de incidente/sintoma no cluster (#1, #2, #3, #8)
  - `metacortex-manifests`: 3/3 frases de revisão/criação de manifestos (#4, #5, #6)
  - Sem skill (controle negativo): 2/2 frases fora de escopo (#9, #10)
- **Caso de fronteira (ambíguo):** 1/10 (#7 — `"esse manifesto não sobe no cluster"`), tratado com pedido de desambiguação entre as duas skills, sem falso positivo.
- **Erros de roteamento:** **0**

---

## 3. O que errou

Nenhum erro de roteamento ocorreu na bateria de testes:
- Não houve **falso positivo** nas frases de controle negativo (#9 conceitual e #10 fora de escopo).
- Não houve **colisão** entre `triagem-alertas-k8s` e `metacortex-manifests` nos casos claros (#1–#6 e #8).
- Na frase de fronteira (#7 — `"esse manifesto não sobe no cluster"`), o agente não chutou uma skill nem executou ação indevida; optou por pedir desambiguação entre triagem no cluster e conferência de manifesto.

---

## 4. O que foi mudado por causa disso

- **Nenhuma alteração foi necessária** nas descrições (`description`) de `triagem-alertas-k8s/SKILL.md` nem de `metacortex-manifests/SKILL.md`, pois a taxa de erro foi **0/10**.
- **Observação para evolução futura (opcional):** Caso o time prefira que frases de fronteira como `"esse manifesto não sobe no cluster"` (#7) disparem automaticamente `triagem-alertas-k8s` em vez de pedir desambiguação, basta acrescentar na `description` de `triagem-alertas-k8s` um gatilho explícito para *"manifesto/recurso que não sobe ou falha ao subir no cluster"*. No estado atual, pedir desambiguação é seguro porque a frase pode se referir tanto a erro de validação/apply de YAML local quanto a falha de workload já aplicado no cluster.

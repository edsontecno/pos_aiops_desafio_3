# Ticket 02 — Triagem de Alertas no Cluster Kubernetes

Repositório de entrega da skill **`triagem-alertas-k8s`**, projetada para conduzir triagens somente leitura de alertas e incidentes em clusters Kubernetes via MCP `flux159/mcp-server-kubernetes`.

---

## 1. A Skill Completa

- **Skill:** [`.cursor/skills/triagem-alertas-k8s/SKILL.md`](.cursor/skills/triagem-alertas-k8s/SKILL.md)
- **Configuração do MCP (somente leitura):** [`.cursor/mcp.json`](.cursor/mcp.json)

A skill define um fluxo em 5 passos (extração de escopo, ponto de entrada por família de sintoma, descida controlada nas camadas `Status → Events → Spec/Config → Logs`, cruzamento de duas fontes para causas relacionais, critério de parada imediata e relatório padronizado), sob regras absolutas de operação somente leitura e mascaramento de `Secrets`.

---

## 2. Origem da Skill

- **Trilha completa do processo:** [`docs/processo-criacao-skill-triagem.md`](docs/processo-criacao-skill-triagem.md)
- **Especificação de produto (PRD 001):** [`docs/prds/001-skill-triagem-alertas-kubernetes.md`](docs/prds/001-skill-triagem-alertas-kubernetes.md)
- **Decisão arquitetural (ADR 001):** [`docs/adrs/001-mcp-kubernetes-somente-leitura.md`](docs/adrs/001-mcp-kubernetes-somente-leitura.md)

**Resumo:** A skill nasceu da demanda de criar um protocolo reproduzível de triagem de alertas no Kubernetes usando o MCP `flux159/mcp-server-kubernetes`, evoluindo de "não destrutivo" para **estritamente somente leitura**. Foi produzida em fases sequenciais:

1. **Maturação:** skill `brainstorm` (modo manual) para fechar escopo, trade-offs e fluxo em camadas.
2. **Verificação externa:** Context7 (`query-docs`) e `WebFetch` para levantar os modos e tools do `flux159/mcp-server-kubernetes` (`ALLOW_ONLY_READONLY_TOOLS=true`).
3. **Especificação:** skill `escrever-prd` (modo manual) → PRD 001.
4. **Decisão arquitetural:** escrita direta → ADR 001.
5. **Produção da skill:** skill `skill-creator` (modo manual) → `SKILL.md`.

---

## 3. Saída Real da Triagem dos Três Chamados

| Chamado | Namespace / Recurso | Sintoma | Causa raiz identificada | Relatório completo |
| --- | --- | --- | --- | --- |
| **1. `nyx-api` fora do ar** | `nyx-prod` / `Deployment/nyx-api` | `0/2` réplicas disponíveis, Service sem endpoints | Limite de memória insuficiente (`limits.memory: 24Mi`), causando `OOMKilled` (`Exit Code 137`) ~1s após o start | [`triagem-nyx-api-oomkilled-2026-12-14.md`](docs/executions/triagem-nyx-api-oomkilled-2026-12-14.md) |
| **2. `orion-web` parado após deploy** | `orion-stg` / `Deployment/orion-web` | `0/3` réplicas após publicar tag `v1.14.2`, pods não substituídos | Imagem `docker.io/fabricioveronez/fake-shop:v1.14.2` não encontrada no registry (`NotFound`), gerando `ImagePullBackOff` | [`triagem-orion-web-imagepull-2026-12-14.md`](docs/executions/triagem-orion-web-imagepull-2026-12-14.md) |
| **3. `kube-news` retornando 503** | `nyx-stg` / `Service/nyx-api` | Pods saudáveis (`Running`/`Ready`), mas HTTP 503 externo | Divergência entre seletor do Service (`app=nyx-api`) e label dos Pods (`app=nyxapi`), deixando `Endpoints/nyx-api` vazio | [`triagem-nyx-stg-503-2026-12-14.md`](docs/executions/triagem-nyx-stg-503-2026-12-14.md) |

---

## 4. Resultado da Matriz de Roteamento

- **Relatório completo:** [`docs/executions/matriz-roteamento-skills-2026-12-14.md`](docs/executions/matriz-roteamento-skills-2026-12-14.md)

**Resumo:** 10 frases testadas em subagentes limpos e isolados avaliando o roteamento entre `triagem-alertas-k8s`, `metacortex-manifests` e ausência de skill:

- **O que disparou:** 9/10 acertos diretos (`triagem-alertas-k8s` em 4/4 frases de incidente; `metacortex-manifests` em 3/3 frases de revisão/criação de manifestos; nenhuma skill em 2/2 frases de controle negativo) e 1/10 caso de fronteira (`"esse manifesto não sobe no cluster"`), em que o agente pediu desambiguação entre as duas skills.
- **O que errou:** **0 erros de roteamento** (sem falsos positivos nem colisões).
- **O que mudou por causa disso:** **Nenhuma alteração foi necessária** nas descrições das skills.

---

## 5. Comparação: Com Skill vs. Sem Skill

- **Relatório completo:** [`docs/executions/comparativo-triagem-com-vs-sem-skill-2026-12-14.md`](docs/executions/comparativo-triagem-com-vs-sem-skill-2026-12-14.md)

Comparação em 4 subagentes paralelos e isolados sobre `manifest/nyx-api.yml` (`nyx-prod`) e `manifest/nyx-stg.yml` (`nyx-stg`):

- **Saída:** Todas as execuções encontraram a causa raiz. **COM skill** entregou relatório padronizado, seção explícita de "Descartado" e **mascarou credenciais sensíveis** (`DB_PASSWORD` e `POSTGRES_PASSWORD`). **SEM skill** trouxe mais itens de revisão estática de YAML, mas **vazou a senha hardcoded (`Pg#123`) em texto plano** nos dois relatórios.
- **Custo (tokens):** Empate técnico em casos curtos (overhead fixo de ~1.325 tokens de entrada do `SKILL.md`, compensado por 10%–18% menos tokens de saída), com vantagem para **COM skill** em escala por evitar `kubectl_logs` desnecessário via *stop condition*.
- **Tempo:** Praticamente equivalente, com leve vantagem para **COM skill** em `nyx-api.yml` por economizar uma chamada remota de `kubectl_logs` e gerar resposta mais concisa.

---

## 6. Curadoria

Detalhes completos em [`docs/processo-criacao-skill-triagem.md`](docs/processo-criacao-skill-triagem.md) (seções 3, 4 e 5) e [`docs/adrs/001-mcp-kubernetes-somente-leitura.md`](docs/adrs/001-mcp-kubernetes-somente-leitura.md).

### O que o método fixou vs. o que ficou a critério do agente

- **Fixado pelo método:** 4 famílias de sintoma e seus pontos de entrada; ordem das camadas (`Status → Events → Spec/Config → Logs`); 4 gatilhos de cruzamento de duas fontes; critério de parada imediata; formato do relatório; lista de 8 tools permitidas (com proibição de `kubectl_generic` e `exec_in_pod`); proibição total de exibir `Secrets`; limite obrigatório em logs; e proibição de trocar contexto sem pedido explícito.
- **A critério do agente:** classificação de sintoma ambíguo (declarando hipótese), seleção de campos específicos em `describe`/spec, interpretação de ruído vs. sinal em events/logs, priorização entre múltiplas hipóteses, limiar entre perguntar escopo ou listar anomalias e redação livre dentro do formato fixo.

### Como foi garantido que a skill não escreve no cluster

A proteção é aplicada em camadas independentes:

1. **Camada de ferramenta (principal):** o servidor MCP em [`.cursor/mcp.json`](.cursor/mcp.json) executa com `ALLOW_ONLY_READONLY_TOOLS=true`, expondo apenas 8 tools de leitura e bloqueando operações de escrita independentemente do agente (ADR 001).
2. **Restrição explícita na skill:** o `SKILL.md` limita o uso às 8 tools de leitura e proíbe `kubectl_generic` e `exec_in_pod`.
3. **Recusa de remediação:** pedidos de aplicação, reinício, escala ou correção durante a triagem são recusados e registrados apenas em "Próximo passo sugerido (não executado)".
4. **Parada imediata:** a coleta é encerrada assim que a causa raiz é confirmada, reduzindo chamadas desnecessárias.
5. **Lacuna documentada para produção:** a camada mais forte — credencial no cluster com **RBAC somente leitura** (`get`, `list`, `watch`) — está registrada como pendência recomendada antes do uso em produção.

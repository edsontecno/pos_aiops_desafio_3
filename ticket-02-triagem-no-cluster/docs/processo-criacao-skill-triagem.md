# Processo de criação da skill de triagem de alertas

Este documento registra como a skill `triagem-alertas-k8s` nasceu, como foi produzida, com quais ferramentas, o que o método fixou, o que ficou a critério do agente e como a restrição de somente leitura foi tratada. Ele serve como trilha de auditoria e como insumo para quem revisar ou substituir a skill.

Data de referência: 14/12/2026.

## 1. Origem

A skill nasceu de um pedido inicial: "preciso criar uma skill para fazer a triagem de um alerta", com dois requisitos já definidos pelo usuário:

- o alerta acontece no Kubernetes;
- a skill usa o MCP `flux159/mcp-server-kubernetes` como acesso ao cluster, em modo não destrutivo.

Durante a conversa, o usuário depois ajustou os requisitos para somente leitura, sem criação nem aplicação, e definiu o fluxo da skill: ponto de partida pelo sintoma, ordem de descida nas camadas, quando cruzar duas fontes, quando parar e limite absoluto de leitura.

## 2. Fases e ferramentas

| Fase | O que foi feito | Ferramenta ou skill | Saída |
| --- | --- | --- | --- |
| 1. Maturação | Análise crítica do escopo, trade-offs, riscos e direção sugerida. Perguntas feitas em lotes curtos, uma por vez quando necessário. | Skill `brainstorm` (modo manual) | Requisitos e decisões registrados na conversa |
| 2. Verificação externa | Consulta às tools do MCP e aos modos de operação do servidor `flux159/mcp-server-kubernetes`. A página do GitHub retornou apenas o título, então o conteúdo veio da documentação indexada pelo Context7, que cita o README e o ADVANCED_README. | Context7 (`query-docs`) e WebFetch | Lista de tools por modo e confirmação da variável `ALLOW_ONLY_READONLY_TOOLS` |
| 3. Especificação | PRD com user stories, regras, edge cases, critérios de aceite, milestone e registro de decisões. Itens não confirmados foram marcados como premissa. | Skill `escrever-prd` (modo manual) | `docs/prds/001-skill-triagem-alertas-kubernetes.md` |
| 4. Decisão arquitetural | ADR sobre a escolha do MCP em modo somente leitura e as alternativas descartadas. | Escrito diretamente, sem template. A skill `escrever-trd` não está instalada no ambiente. | `docs/adrs/001-mcp-kubernetes-somente-leitura.md` |
| 5. Produção da skill | Rascunho do `SKILL.md` derivado do PRD e do ADR, com o fluxo de cinco etapas e o formato de relatório. | Skill `skill-creator` (modo manual), na parte de intenção e escrita do SKILL.md | `.cursor/skills/triagem-alertas-k8s/SKILL.md` |
| 6. Documentação do processo | Este arquivo. | Escrita direta | `docs/processo-criacao-skill-triagem.md` |

Ficaram pendentes as etapas de teste e de otimização da descrição do skill-creator. Elas não foram executadas, e a skill ainda não foi validada contra um cluster real.

## 3. O que o método fixou

Estas decisões estão no PRD, no ADR ou nas regras absolutas da skill. Não ficam a critério do agente.

- **Ponto de entrada:** quatro famílias de sintoma (Pod/Crash, Rede/Indisponibilidade, Recursos/Node, Rollout/Config), cada uma com seu recurso inicial.
- **Ordem das camadas:** Status, depois Events, depois Spec/Config e Dependências, e só então Logs.
- **Cruzamento de duas fontes:** quatro gatilhos definidos (Pending, 5xx com Pod Ready, OOMKilled ou throttling, rollout travado).
- **Critério de parada:** causa com evidência direta, ou status "Inconclusivo no cluster" quando todas as camadas relevantes forem esgotadas.
- **Formato do relatório:** Status, Escopo, Sintoma, Camadas verificadas, Evidências, Causa raiz, Descartado e Próximo passo sugerido.
- **Tools permitidas:** somente as oito tools do modo somente leitura. `kubectl_generic` e `exec_in_pod` são proibidas.
- **Secrets:** nenhum valor é exibido em nenhuma circunstância.
- **Logs:** sempre com limite.
- **Contexto:** a skill não troca de contexto sem pedido explícito.

## 4. O que ficou a critério do agente

Estes pontos são julgamento do agente. A skill orienta, mas não os fixa.

- **Classificação de sintoma ambíguo:** a skill manda escolher a família mais provável e declarar a hipótese. A escolha em si é do agente.
- **Campos lidos em `describe` e na spec:** a skill lista os campos relevantes, mas o agente decide quais olhar em cada caso.
- **Interpretação de events e logs:** decidir se um event ou uma linha de log é a causa ou só ruído.
- **Priorização de hipóteses:** quando há mais de uma causa possível, o agente escolhe a de evidência mais direta.
- **Parâmetros de `kubectl_logs`:** a skill manda conferir o schema da tool, mas os nomes exatos dos parâmetros de limite ainda não foram verificados no servidor real.
- **Quando pedir escopo ao usuário:** a skill diz para perguntar quando o alerta não restringe o escopo, mas o limite entre "pergunta" e "investigação ampla" é julgamento do agente.
- **Redação do relatório:** o formato é fixo, mas o texto de cada campo é livre.

## 5. Como a skill garante que não escreve no cluster

A garantia vem de camadas independentes. Nenhuma delas sozinha é suficiente.

1. **Configuração do servidor MCP (principal).** O servidor roda com `ALLOW_ONLY_READONLY_TOOLS=true`, que expõe apenas as oito tools de leitura e bloqueia qualquer operação de escrita. Esta é a única camada que impede a escrita mesmo que o agente tente. Está registrada no ADR 001. **Status: baseado na documentação, não testado no servidor real.**
2. **Lista de tools na skill.** O `SKILL.md` restringe o agente às tools de leitura e proíbe `kubectl_generic` e `exec_in_pod`. Essa camada depende da obediência do agente.
3. **Recusa de pedido de correção.** Se o usuário pedir para aplicar, reiniciar, escalar ou corrigir durante a triagem, o agente recusa e registra a ação como próximo passo sugerido.
4. **Parada imediata.** A skill encerra a coleta assim que há causa, o que reduz o número de chamadas e a exposição a erros.

**Lacuna conhecida:** a proteção mais forte seria uma credencial do cluster com RBAC somente leitura (um ServiceAccount com `get`, `list` e `watch`, sem `create`, `patch`, `update` nem `delete`). Essa camada não está implementada. Ela protege mesmo se o servidor MCP for mal configurado ou substituído. Recomendo implementá-la antes de usar a skill em um cluster de produção.

## 6. Pendências

- Validar no servidor real, com a versão fixada, o conjunto de tools exposto em modo somente leitura.
- Testar que chamadas de escrita são recusadas pelo servidor.
- Confirmar os parâmetros de limite de `kubectl_logs`.
- Confirmar o comportamento de masking em `kubectl get secrets` e a exposição de variáveis de ambiente em `describe`.
- Criar credencial com RBAC somente leitura (ver seção 5).
- Executar os testes do skill-creator (prompts de alerta e revisão das respostas) e otimizar a descrição da skill.
- Decidir se o ADR 001 será revisado caso o MCP seja substituído.

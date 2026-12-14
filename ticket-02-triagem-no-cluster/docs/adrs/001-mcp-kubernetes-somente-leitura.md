---
adr_number: "001"
status: aceita
date: 14/12/2026
prd_refs: ["001"]
references:
  - "https://github.com/flux159/mcp-server-kubernetes"
---

# ADR 001: Usar o MCP `flux159/mcp-server-kubernetes` em modo somente leitura para acesso ao cluster

## Contexto

A skill de triagem de alertas (PRD 001) precisa consultar o cluster Kubernetes para identificar a causa de um alerta. Essa consulta deve ser estritamente somente leitura: a skill não cria, aplica, edita, escala, faz rollout nem exclui nada, e não expõe valores de `Secrets`.

Confiar apenas na instrução dada ao agente não basta como garantia. O agente pode ser induzido ou cometer um erro, então a restrição precisa valer no nível da ferramenta de acesso.

A documentação do `flux159/mcp-server-kubernetes` (consultada em 14/12/2026 via Context7, com base no README e no ADVANCED_README do repositório) define três modos:

| Modo (variável de ambiente) | Tools disponíveis | Adequado ao requisito? |
|---|---|---|
| Padrão (sem variável) | Todas, incluindo `kubectl_apply`, `kubectl_delete`, `kubectl_generic`, `exec_in_pod`, Helm | Não |
| Não destrutivo (`ALLOW_ONLY_NON_DESTRUCTIVE_TOOLS=true`) | Bloqueia apenas exclusão, `kubectl_generic`, `exec_in_pod` e afins. Mantém `kubectl_apply`, `kubectl_create`, `kubectl_scale`, `kubectl_patch`, `kubectl_rollout`, Helm install/upgrade e `port_forward` | Não |
| Somente leitura (`ALLOW_ONLY_READONLY_TOOLS=true`) | `kubectl_get`, `kubectl_describe`, `kubectl_logs`, `kubectl_context`, `kubectl_reconnect`, `explain_resource`, `list_api_resources`, `ping` | Sim |

## Decisão

Configurar o MCP `flux159/mcp-server-kubernetes` com `ALLOW_ONLY_READONLY_TOOLS=true` como ferramenta única de acesso ao cluster pela skill de triagem.

A skill também tem a regra própria de não usar mutação e de não exibir `Secrets` (PRD 001, US05). A configuração do servidor e a regra da skill formam duas camadas independentes de proteção.

## Alternativas consideradas

- **Modo não destrutivo (`ALLOW_ONLY_NON_DESTRUCTIVE_TOOLS=true`).** Descartado: mantém criação e aplicação habilitadas, o que contraria o requisito.
- **Confiar apenas na regra da skill, com o servidor em modo padrão.** Descartado: a restrição deixa de ser garantida pela ferramenta e depende só da obediência do agente.
- **Acesso direto via `kubectl` no shell, sem MCP.** Não avaliado em profundidade. Descartado nesta decisão porque a skill foi definida para usar o MCP (requisito de entrada do projeto). Se o MCP for substituído no futuro, este ADR deve ser revisto.

## Consequências

**Positivas:**
- A mutação fica bloqueada pela própria ferramenta, mesmo que a skill ou o agente tentem executá-la.
- O conjunto de tools fica pequeno e conhecido, o que facilita a lista de tools permitidas na skill.

**Negativas e limitações:**
- **Masking de Secrets parcial.** O servidor mascara valores apenas em `kubectl get secrets`. Valores de variáveis de ambiente aparecem em texto plano em `describe` e na spec de Pods. A proteção final depende da regra da skill (PRD 001, US05).
- **`kubectl_context` altera o kubeconfig local** ao trocar de contexto. Não altera o cluster, mas a skill deve evitar trocar de contexto sem necessidade.
- **Divergência na documentação.** O README lista 8 tools no modo somente leitura, incluindo `kubectl_reconnect`. O ADVANCED_README lista 7, sem ela. Vale confirmar no servidor real.
- **Versão não fixada.** O servidor é executado via `npx mcp-server-kubernetes`, sem versão definida. A implementação deve fixar a versão para evitar mudanças silenciosas no conjunto de tools.

## Pendências de validação

- Confirmar no servidor real, com a versão fixada, o conjunto exato de tools exposto com `ALLOW_ONLY_READONLY_TOOLS=true`.
- Testar que chamadas de mutação (ex.: `kubectl_apply`, `kubectl_patch`) são recusadas pelo servidor.
- Confirmar o comportamento de masking em `kubectl get secrets` e a exposição de env vars em `describe`.

## Referências

- [flux159/mcp-server-kubernetes](https://github.com/flux159/mcp-server-kubernetes) — repositório do servidor MCP, com a seção de modos de operação.
- [PRD 001: Skill de Triagem de Alertas no Kubernetes](../prds/001-skill-triagem-alertas-kubernetes.md) — requisitos que motivam esta decisão.

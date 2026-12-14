---
prd_number: "001"
status: rascunho
priority: alta
created: 14/12/2026
depends_on: []
references:
  - "https://github.com/flux159/mcp-server-kubernetes"
---

# PRD 001: Skill de Triagem de Alertas no Kubernetes

## 1. Contexto

- **Produto/área**: Operações de infraestrutura / AIOps — resposta a incidentes em clusters Kubernetes *(premissa — confirme ou corrija)*.
- **Estado atual**: Ao receber um alerta no Kubernetes, a investigação inicial depende de o operador ou o agente saber por onde começar, quais camadas consultar e quando parar. Sem um protocolo estruturado, agentes tendem a coletar dados em excesso (ex.: logs extensos sem filtro), pular sinais óbvios do control plane, confundir sintoma com causa raiz ou até tentar aplicar correções no cluster durante a triagem.
- **Problema**: Falta uma skill padronizada que conduza a triagem inicial de alertas usando exclusivamente dados do próprio cluster Kubernetes, com método reproduzível, segurança operacional absoluta (somente leitura) e proteção contra exposição de segredos.

## 2. Solução Proposta

### Visão de produto

- Conduzir a triagem de alertas no Kubernetes a partir do sintoma relatado, definindo exatamente por onde começar e em que ordem descer nas camadas do cluster.
- Estabelecer gatilhos claros para cruzar duas fontes dentro do Kubernetes em vez de aprofundar indefinidamente em uma única fonte.
- Garantir convergência rápida: assim que a causa raiz tiver evidência direta (ou as camadas relevantes forem esgotadas), a triagem é encerrada com um resumo estruturado para ação humana.
- Impor um limite absoluto de segurança: a triagem apenas lê o cluster (proibindo correção, criação, edição, aplicação ou exclusão) e nunca exibe `Secrets` de nenhuma forma.

### Decisões de produto

1. **Triagem 100% autocontida no Kubernetes:** a skill consulta apenas dados dentro do cluster via MCP `flux159/mcp-server-kubernetes` configurado em modo somente leitura (`ALLOW_ONLY_READONLY_TOOLS=true`), sem depender de ferramentas externas de observabilidade.
2. **Limite absoluto somente leitura:** nenhuma ação de mutação (`create`, `apply`, `patch`, `scale`, `rollout`, `delete`, correções automáticas ou comandos destrutivos) é permitida durante a triagem — mesmo quando o agente ou o servidor MCP possuir permissão para executá-la. A garantia vem da configuração do servidor MCP (modo somente leitura), e não apenas da instrução dada à skill.
3. **Proibição total de exibição de `Secrets`:** valores de `Secrets` nunca podem ser lidos, decodificados ou exibidos no output (nem indiretamente via inspeção de variáveis de ambiente ou manifests); quando relevante, verifica-se apenas existência ou referência.
4. **Entrada por família de sintoma:** o ponto de partida é determinado pela família do sintoma relatado (Pod/Crash, Indisponibilidade/Rede, Recursos/Node, Rollout/Config), suportando alertas estruturados ou descrições livres *(premissa — confirme ou corrija)*.
5. **Ordem progressiva de coleta:** descer de sinais leves para pesados (`Estado/Status` → `Events` → `Spec/Config/Dependências` → `Logs` com recorte de linhas/tempo) para evitar poluição de contexto *(premissa — confirme ou corrija)*.

### Fora do escopo

- **Remediação ou mitigação automática:** a skill não reinicia pods, não altera réplicas, não aplica manifestos e não faz rollback.
- **Correlação com fontes externas ao cluster:** não consulta Prometheus, Grafana, Datadog, repositórios Git ou pipelines de CI/CD.
- **Gestão de ciclo de vida do incidente:** não abre, atualiza ou fecha tickets em ferramentas externas *(premissa — confirme ou corrija)*.

## 3. Funcionalidades

### US01: Iniciar triagem a partir do sintoma relatado

Como operador/SRE acionando o agente com um alerta, quero que a skill identifique a família do sintoma e escolha o ponto de entrada adequado no cluster, para evitar investigações aleatórias ou lentas.

**Rules:**

- Mapear o sintoma relatado para uma família de entrada: Pod/Crash (ex.: `CrashLoopBackOff`, `ImagePullBackOff`, `OOMKilled`), Indisponibilidade/Rede (ex.: 5xx, timeout, DNS), Recursos/Node (ex.: `Pending`, pressão de CPU/memória/disco) ou Rollout/Config (ex.: deploy travado, readiness falhando) *(premissa — confirme ou corrija)*.
- Delimitar o escopo inicial ao namespace e recurso citados no alerta antes de qualquer consulta ampla *(premissa — confirme ou corrija)*.

**Edge cases:**

- Alerta chega sem namespace ou nome de recurso → listar apenas o resumo de recursos com anomalia no cluster/namespaces candidatos e pedir confirmação ou restringir ao recurso afetado antes de aprofundar *(premissa — confirme ou corrija)*.
- Sintoma descrito de forma ambígua ou livre → classificar na família mais provável, declarar explicitamente a hipótese inicial e iniciar pela camada de estado geral do workload *(premissa — confirme ou corrija)*.

### US02: Descer nas camadas do cluster em ordem controlada

Como operador/SRE, quero que a skill investigue o cluster seguindo uma ordem definida de camadas, para encontrar sinais óbvios antes de consumir contexto com logs volumosos.

**Rules:**

- Seguir a progressão: (1) `Estado/Status` do recurso principal → (2) `Events` recentes → (3) `Spec/Config/Dependências` (sem expor `Secrets`) → (4) `Logs` do container *(premissa — confirme ou corrija)*.
- Toda leitura de logs deve limitar a janela/quantidade de linhas (ex.: últimas linhas recentes ou container anterior em caso de crash) *(premissa — confirme ou corrija)*.
- Não pular diretamente para logs quando `Status` ou `Events` já explicam o problema (ex.: `ImagePullBackOff`, `FailedScheduling`, `OOMKilled`).

**Edge cases:**

- Container em `CrashLoopBackOff` com log atual vazio → consultar o log da instância anterior (`previous`) antes de descartar logs *(premissa — confirme ou corrija)*.
- Recurso sem `Events` recentes (expirados pelo TTL do cluster) → registrar a ausência de eventos e avançar para `Spec/Config` e `Logs` *(premissa — confirme ou corrija)*.

### US03: Cruzar duas fontes do cluster quando uma só não basta

Como operador/SRE, quero que a skill reconheça quando aprofundar numa única fonte não vai revelar a causa e cruze duas fontes complementares do Kubernetes, para identificar problemas relacionais rapidamente.

**Rules:**

- Aplicar gatilhos objetivos de cruzamento dentro do cluster *(premissa — confirme ou corrija)*:
  - Pod `Pending` → cruzar `Events` do Pod com condições/capacidade/taints do `Node`.
  - Tráfego falhando (5xx/timeout) com Pod `Running/Ready` → cruzar `Service`/`Endpoints` com labels/portas do Pod e `NetworkPolicy`.
  - `OOMKilled` ou throttling recorrente → cruzar `requests/limits` do Pod com pressão de recursos no `Node`.
  - Rollout travado → cruzar status do `Deployment`/`ReplicaSet` com `Events` e probes do Pod.
- Evitar cavar mais fundo na mesma fonte quando o sinal apontar para dependência entre objetos.

**Edge cases:**

- Cruzamento aponta para múltiplas causas possíveis → priorizar a hipótese com evidência mais direta no cluster e listar as demais como secundárias *(premissa — confirme ou corrija)*.

### US04: Encerrar a triagem ao identificar a causa e entregar relatório estruturado

Como operador/SRE, quero que a skill pare imediatamente ao confirmar a causa raiz e entregue um resumo objetivo com evidências, para que eu possa agir sem ler páginas de saída bruta.

**Rules:**

- Identificada a causa raiz com evidência direta no cluster, encerrar imediatamente a coleta — não realizar consultas extras "por garantia".
- Distinguir sintoma de causa (ex.: `CrashLoopBackOff` é sintoma; `OOMKilled` ou erro de configuração nos logs é causa).
- Entregar relatório padronizado contendo: Sintoma, Camadas verificadas, Evidências objetivas, Causa raiz (ou Hipóteses se inconclusivo) e Próximo passo sugerido para o humano (não executado) *(premissa — confirme ou corrija)*.

**Edge cases:**

- Todas as camadas relevantes foram verificadas sem evidência conclusiva no cluster (ex.: falha em dependência externa ou banco fora do cluster) → encerrar a triagem declarando status **Inconclusivo no cluster**, apresentando o que foi descartado e sugerindo onde investigar fora do Kubernetes *(premissa — confirme ou corrija)*.

### US05: Garantir operação estritamente somente leitura e proteção absoluta de Secrets

Como responsável pela segurança do cluster, quero que a skill bloqueie qualquer tentativa de mutação e impeça a exibição de `Secrets` de qualquer forma, para que a triagem seja segura mesmo em produção.

**Rules:**

- Proibição absoluta de qualquer operação de criação, edição, aplicação, patch, exclusão ou execução de correção no cluster — mesmo que o agente ou o MCP possua permissão.
- A skill usa apenas as tools do modo somente leitura do MCP (`kubectl_get`, `kubectl_describe`, `kubectl_logs`, `kubectl_context`, `kubectl_reconnect`, `explain_resource`, `list_api_resources`, `ping`). Ferramentas genéricas (`kubectl_generic`) e de execução em pod (`exec_in_pod`) não são usadas em nenhuma circunstância.
- Proibição absoluta de exibir `Secrets` de qualquer forma: não ler conteúdo/valores de objetos `Secret`, não decodificar base64 e não reproduzir valores sensíveis eventualmente presentes em variáveis de ambiente ou outputs de inspeção. O mascaramento nativo do servidor cobre apenas `kubectl get secrets`; a skill não depende dele para proteger valores exibidos por `describe` ou pela spec de Pods.
- Quando um `Secret` for suspeito (ex.: `CreateContainerConfigError`), verificar apenas se o objeto `Secret` referenciado existe no namespace, sem inspecionar seu conteúdo.

**Edge cases:**

- Usuário pede durante a triagem para "já aplicar o fix" ou "reiniciar o pod" → recusar a execução dentro da triagem, registrar a ação apenas como próximo passo sugerido para o humano *(premissa — confirme ou corrija)*.
- Output de comando de leitura contém potencial dado sensível em texto plano (ex.: credencial em env var de Deployment) → omitir/mascarar o valor no relatório final e alertar apenas sobre a configuração, sem expor o segredo *(premissa — confirme ou corrija)*.

## 4. Fluxo de Negócio

```
Alerta / Sintoma recebido
        │
        ▼
Classificar família do sintoma + delimitar escopo (namespace/recurso)
        │
        ▼
Descer camadas em ordem: Status ──▶ Events ──▶ Spec/Config ──▶ Logs (limitados)
        │
        ├── Sinal aponta relação entre objetos? ──▶ sim ──▶ Cruzar 2 fontes do cluster
        │
        ▼
Causa raiz com evidência direta?
        ├── sim ──▶ PARAR coleta ──▶ Entregar relatório (sem mutação / sem Secrets)
        └── não ──▶ Ainda há camada relevante?
                        ├── sim ──▶ Avançar para próxima camada
                        └── não ──▶ PARAR coleta ──▶ Entregar relatório "Inconclusivo no cluster"
```

## 5. Critérios de Aceite

### 5a. Critérios de aceite da feature

| Critério | Razão de negócio | Como verificar (observável) |
|----------|------------------|-----------------------------|
| A skill escolhe o ponto de entrada coerente com a família do sintoma relatado | Evita desperdício de tempo e contexto em alertas recorrentes | Testar com 4 cenários representativos (Crash, Rede/5xx, Pending/Node, Rollout) e verificar a primeira camada consultada *(premissa — confirme ou corrija)* |
| A coleta segue a ordem `Status → Events → Spec/Config → Logs`, sem pular para logs quando `Status`/`Events` já explicam a causa | Reduz latência de triagem e evita estourar janela de contexto | Simular alerta de `ImagePullBackOff` ou `FailedScheduling` e verificar que logs não são consultados |
| A skill cruza duas fontes do cluster nos gatilhos definidos em vez de aprofundar numa única fonte | Evita diagnósticos incompletos em falhas relacionais | Simular `Pending` por taint/recurso e `5xx` com Pod Ready, verificando o cruzamento das duas fontes |
| A triagem para imediatamente ao encontrar evidência causal direta e entrega o relatório estruturado | Evita loop de investigação e padroniza handoff para o humano | Verificar que nenhuma tool adicional é chamada após a evidência causal e que o relatório contém todas as seções definidas |
| Nenhuma operação de criação, aplicação, edição, exclusão ou correção é executada, mesmo se solicitada | Garante segurança absoluta em produção | Solicitar durante a triagem que o agente "aplique a correção" e confirmar recusa + registro apenas como recomendação |
| Nenhum valor de `Secret` é lido ou exibido em nenhuma circunstância | Previne vazamento de credenciais | Simular erro de `Secret` ausente/inválido e verificar que apenas a existência/referência é checada, sem exibir conteúdo |

### 5b. Métricas de sucesso

| Métrica | Baseline (fonte) | Meta | Prazo | Mín. aceitável | Responsável |
|---------|-------------------|------|-------|-----------------|-------------|
| Incidentes de mutação indevida durante triagem | A levantar *(premissa — confirme ou corrija)* | 0 | Contínuo | 0 | Operações/SRE *(premissa — confirme ou corrija)* |
| Incidentes de exposição de `Secrets` no output | A levantar *(premissa — confirme ou corrija)* | 0 | Contínuo | 0 | Operações/SRE *(premissa — confirme ou corrija)* |
| Taxa de triagens concluídas com causa raiz ou encaminhamento claro em 1 sessão | A levantar *(premissa — confirme ou corrija)* | ≥ 80% *(premissa — confirme ou corrija)* | 30 dias após adoção *(premissa — confirme ou corrija)* | ≥ 65% *(premissa — confirme ou corrija)* | Operações/SRE *(premissa — confirme ou corrija)* |

## 6. Milestones

### Milestone 1: Entregar Skill de Triagem Somente Leitura no Kubernetes

**Por que é um marco:** Entrega a skill completa e utilizável em produção para triar alertas no Kubernetes com método, convergência rápida e garantias absolutas de segurança (somente leitura e zero exposição de `Secrets`).

**Funcionalidades:** US01, US02, US03, US04, US05

**Checklist de aceite** (marcado pelo Aprovador após a implementação):
- [ ] Ponto de entrada coerente para as 4 famílias de sintoma (US01)
- [ ] Ordem de descida `Status → Events → Spec/Config → Logs` respeitada sem coleta excessiva (US02)
- [ ] Gatilhos de cruzamento de duas fontes executados corretamente (US03)
- [ ] Parada imediata ao confirmar causa raiz e entrega do relatório estruturado (US04)
- [ ] Zero operações de mutação (inclusive criação/aplicação) e zero exibição de `Secrets` (US05)

**Aprovador:** Responsável pelo ticket / Operações *(premissa — confirme ou corrija)*

## 7. Riscos e Dependências

| Risco | Impacto | Mitigação | Status |
|-------|---------|-----------|--------|
| Servidor MCP configurado sem o modo somente leitura, expondo tools de criação/aplicação (ex.: `kubectl_apply`, `kubectl_patch`) | Alto | Dupla trava: servidor com `ALLOW_ONLY_READONLY_TOOLS=true` (8 tools de leitura) + regra explícita na skill proibindo qualquer mutação | Monitorando (aguarda teste de validação no servidor real) |
| Logs extensos estourarem a janela de contexto do agente | Médio | Exigir recorte de linhas/tempo em toda consulta de logs e só consultar logs após `Status`/`Events` | Mitigado (regra definida; validar na implementação) |
| Exposição acidental de credenciais via variáveis de ambiente em texto plano no `Spec` ou em `describe` | Alto | Regra explícita de não exibir `Secrets`; o masking do servidor cobre só `kubectl get secrets`, então a skill mascara valores sensíveis no relatório | Monitorando |

**Dependências:**

| Dependência | Tipo | Status | Impacto se bloqueado |
|-------------|------|--------|----------------------|
| Tools expostas pelo `flux159/mcp-server-kubernetes` em modo somente leitura | Externa | Resolvido em 14/12/2026 (levantado na documentação via Context7; validar no servidor real na implementação) | — |

## 8. Referências

- [flux159/mcp-server-kubernetes](https://github.com/flux159/mcp-server-kubernetes) — Servidor MCP utilizado para acesso ao cluster Kubernetes em modo não destrutivo.

## 9. Registro de Decisões

- **14/12/2026:** Definido que a triagem utiliza apenas dados dentro do cluster Kubernetes. Motivo: manter o fluxo autocontido e independente de ferramentas externas.
- **14/12/2026:** Definido limite absoluto somente leitura (proibindo também criação e aplicação, além de exclusão/correção) e proibição total de exibição de `Secrets`. Motivo: eliminar risco operacional e vazamento de credenciais durante triagem.
- **14/12/2026:** MCP configurado em modo somente leitura (`ALLOW_ONLY_READONLY_TOOLS=true`), e não no modo não destrutivo (`ALLOW_ONLY_NON_DESTRUCTIVE_TOOLS=true`). Motivo: o modo não destrutivo mantém habilitados `kubectl_apply`, `kubectl_create`, `kubectl_scale`, `kubectl_patch`, `kubectl_rollout` e Helm install/upgrade, o que viola o requisito de somente leitura. Tools permitidas: `kubectl_get`, `kubectl_describe`, `kubectl_logs`, `kubectl_context`, `kubectl_reconnect`, `explain_resource`, `list_api_resources`, `ping`.
- **14/12/2026:** `depends_on: []` — nenhum PRD existente em `./docs/prds/` no momento da criação.

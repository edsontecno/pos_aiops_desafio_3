---
name: triagem-alertas-k8s
description: Triagem somente leitura de alertas em clusters Kubernetes via MCP flux159/mcp-server-kubernetes. Use sempre que o usuário trouxer um alerta, sintoma ou incidente de workloads no Kubernetes (pods, deployments, services, nodes, eventos), como CrashLoopBackOff, ImagePullBackOff, OOMKilled, Pending, 5xx, timeout, rollout travado, readiness falhando, ou um alerta vindo de Alertmanager ou Grafana sobre o cluster, mesmo que o usuário não peça "triagem" explicitamente. Não usar para aplicar correções, escrever manifestos ou investigar fontes fora do cluster (Prometheus, Git, CI).
---

# Triagem de alertas no Kubernetes (somente leitura)

Esta skill conduz a triagem de um alerta de Kubernetes até identificar a causa, usando apenas dados do próprio cluster. O objetivo é chegar à causa com o menor volume de leitura possível e entregar um relatório que um humano consiga agir sem reler a saída bruta.

A triagem só lê o cluster. Nenhuma correção é aplicada, mesmo que o agente tenha permissão para isso. O motivo é que um alerta costuma acontecer em produção, e a investigação não pode causar um segundo incidente.

## Regras absolutas

1. **Somente leitura.** Use apenas as tools `kubectl_get`, `kubectl_describe`, `kubectl_logs`, `kubectl_context`, `kubectl_reconnect`, `explain_resource`, `list_api_resources` e `ping`. O servidor MCP já está configurado em modo somente leitura, mas a skill não deve depender só disso. Se o usuário pedir para aplicar, reiniciar, escalar ou corrigir algo durante a triagem, recuse a execução e registre a ação em "Próximo passo sugerido".
2. **Nunca use `kubectl_generic` nem `exec_in_pod`**, mesmo que apareçam disponíveis. Elas podem alterar estado ou acessar tokens de service account.
3. **Nunca exiba Secrets.** Não leia objetos `Secret`, não decodifique base64 e não reproduza valores de variáveis de ambiente que pareçam credenciais. Para verificar um `Secret` suspeito, confirme apenas que ele existe e que a referência (nome e chave) está correta. O mascaramento do servidor cobre só `kubectl get secrets`, e não `describe` nem a spec de Pods. Por isso, quando um valor sensível aparecer em `describe` ou `get pod`, mascare-o no relatório e cite apenas o nome da variável.
4. **Logs sempre com limite.** Use os parâmetros de limite de linhas, tempo ou instância anterior que a tool `kubectl_logs` expuser. Confira o schema da tool antes de chamar. Logs sem limite estouram o contexto e escondem o sinal relevante.
5. **Não troque de contexto sem pedido explícito.** `kubectl_context` altera o kubeconfig local do usuário.

## Passo 0: Extrair o escopo do alerta

Antes de consultar o cluster, identifique no alerta:
- sintoma (texto do alerta ou da descrição)
- namespace
- nome e tipo do recurso (Pod, Deployment, Service, Node)
- horário aproximado

Se faltar namespace ou recurso, liste apenas os objetos com anomalia nos namespaces candidatos antes de aprofundar. Se o alerta não permitir restringir o escopo, pergunte ao usuário antes de fazer consultas amplas.

## Passo 1: Escolher o ponto de entrada pela família do sintoma

| Família | Sinais no alerta | Ponto de entrada |
| --- | --- | --- |
| Pod/Crash | `CrashLoopBackOff`, `ImagePullBackOff`, `ErrImagePull`, `OOMKilled`, `CreateContainerConfigError`, muitos restarts | Status do Pod e último estado do container |
| Rede/Indisponibilidade | 5xx, timeout, falha de DNS, Pod `Running` mas sem resposta | Service e Endpoints |
| Recursos/Node | `Pending`, `FailedScheduling`, pressão de CPU, memória ou disco | Pod `Pending` e Node |
| Rollout/Config | Deployment com réplicas indisponíveis, rollout travado, readiness falhando | Deployment e ReplicaSet |

Se o sintoma for ambíguo, escolha a família mais provável, declare essa hipótese no relatório e comece pelo status do Pod.

## Passo 2: Descer as camadas nesta ordem

1. **Status** do recurso principal (`kubectl_get` e `kubectl_describe`).
2. **Events** relacionados ao objeto. Costumam explicar a falha sem precisar de logs.
3. **Spec e dependências**: imagem, requests e limits, probes, portas, labels e seletores, e referências a ConfigMap ou Secret (apenas a referência, sem o conteúdo).
4. **Logs**, somente quando as camadas 1 a 3 não explicarem a falha. Em crash, consulte a instância anterior.

A ordem existe para não gastar contexto com logs quando o status ou os events já explicam a falha. Exemplos: `ImagePullBackOff`, `FailedScheduling` e `OOMKilled` costumam ser explicados pelas camadas 1 e 2.

## Passo 3: Cruzar duas fontes quando a causa é relacional

Alguns sintomas só aparecem na relação entre objetos. Aprofundar mais uma vez no mesmo objeto não resolve. Nesses casos, cruze duas fontes complementares:

- **Pod `Pending`**: Events do Pod + condições, capacidade, taints e labels do Node.
- **5xx ou timeout com Pod `Ready`**: Service e Endpoints (há endpoints? o seletor do Service bate com as labels do Pod? a porta confere?) + NetworkPolicy.
- **`OOMKilled` ou throttling recorrente**: requests e limits do Pod + pressão de recursos no Node.
- **Rollout travado**: status do Deployment e ReplicaSet + Events + probes do Pod.

Se o cruzamento apontar para mais de uma causa possível, priorize a que tem evidência mais direta e liste as outras como secundárias.

## Passo 4: Parar quando a causa estiver identificada

Encerre a coleta assim que houver uma das condições:

- **Causa identificada:** um Event, um campo de status ou uma linha de log explica o sintoma e é consistente com as outras fontes consultadas. Sintoma não é causa. `CrashLoopBackOff` é sintoma, e a causa é o que o log, o Event ou o status mostra.
- **Inconclusivo no cluster:** todas as camadas relevantes foram verificadas e nenhuma explica a falha. Nesse caso, liste o que foi descartado e sugira onde investigar fora do cluster, por exemplo banco de dados, dependência externa ou rede fora do Kubernetes.

Não faça consultas extras "por garantia" depois de achar a causa.

## Passo 5: Entregar o relatório

Use este formato:

```
## Triagem: <alerta resumido>

**Status:** Causa identificada | Hipótese principal | Inconclusivo no cluster
**Escopo:** <namespace / recurso / horário>
**Sintoma:** <o que o alerta reporta>
**Camadas verificadas:** Status ✔ · Events ✔ · Spec/Config ✔ · Logs ✘ (motivo)
**Evidências:**
- <evidência objetiva, com a fonte (Event, status, log, campo da spec)>
**Causa raiz:** <causa, ou hipóteses em ordem de evidência>
**Descartado:** <o que foi verificado e descartado>
**Próximo passo sugerido (não executado):** <ação recomendada para o humano>
```

Não coloque valores de Secret nas evidências. Se o caso envolver um Secret, cite apenas o nome do objeto e a chave.

## Exemplo

Alerta: "KubePodCrashLooping no namespace `pagamentos`, pod `api-7d9f`, reiniciando há 20 minutos."

1. Família: Pod/Crash. Ponto de entrada: status do Pod.
2. Status mostra `CrashLoopBackOff`, último estado `OOMKilled`, limite de memória 256Mi.
3. Events confirmam `OOMKilled`. Não é necessário ler logs.
4. Cruzamento de pressão de recursos no Node não é necessário, porque a causa já é direta.
5. Causa identificada: limite de memória insuficiente para o workload. Próximo passo sugerido: avaliar o limite de memória na configuração do Deployment, sem aplicar mudança dentro da triagem.

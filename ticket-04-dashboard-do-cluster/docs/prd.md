# PRD — Dashboard Local do Cluster Kubernetes

## 1. Visão Geral e Problema

Toda triagem de incidentes em Kubernetes começa com a mesma sequência repetitiva de seis a dez comandos no terminal (`kubectl get ns`, `get pods`, `get deploy`, `get svc`, `get endpointslices`, `get events`) para montar o retrato inicial de um namespace.

Este produto é uma **aplicação web local, somente leitura**, executada na estação de trabalho do operador com base no `current-context` do seu `kubeconfig`, com o objetivo de **encurtar os primeiros minutos de cada chamado** sem substituir o terminal.

## 2. Usuários-Alvo

- Engenheiros de plataforma, SREs e time de infraestrutura que realizam triagem de incidentes em clusters Kubernetes.

## 3. Escopo (Primeira Fatia)

### 3.1 Dentro do escopo
- Leitura exclusiva do `current-context` do kubeconfig no momento em que a aplicação sobe.
- Exibição dos **Namespaces** do cluster (com fallback para o namespace do contexto + entrada manual caso `list namespaces` retorne `403 Forbidden`).
- Exibição de **Pods** do namespace selecionado: fase, prontidão (`Pronto (K8s)`), contagem de reinícios, motivo quando em falha (`waiting.reason` / `lastState.terminated.reason`) e sinalização quando não há `readinessProbe` declarada.
- Exibição de **Deployments**: réplicas prontas sobre desejadas (`ready/desired`) e condição `Available`.
- Exibição de **Services** e indicação se possuem endpoints prontos (via `EndpointSlice`).
- Exibição de **Eventos recentes** do namespace selecionado.
- **Filtro por namespace** e **busca por nome** (case-insensitive) aplicada aos recursos exibidos.
- **Atualização automática** via polling a cada 30 segundos + botão de atualização manual.
- **Tratamento gracioso de falhas** (sem tela em branco nem stack trace) para:
  1. Cluster inacessível;
  2. Credencial expirada;
  3. Permissão negada parcial (`403 Forbidden` em um tipo de recurso enquanto os demais continuam acessíveis).
- **Garantia estrutural de operação somente leitura** (nenhuma operação de escrita na aplicação).

### 3.2 Fora do escopo
- Multicluster, seletor de cluster ou troca de contexto por dentro da aplicação.
- Qualquer operação de escrita (`apply`, `delete`, `scale`, `restart`, `exec`, `port-forward`).
- Logs de container, visualização de YAML bruto, métricas de CPU/memória e histórico persistido de eventos.

## 4. Requisitos de Semântica e Honestidade Operacional

- **Campos ausentes não são campos vazios:** `readyReplicas` ausente em um `Deployment` deve ser exibido como `0`; `EndpointSlice` sem campo `endpoints` deve indicar `0` endereços prontos.
- **"Pronto" não significa "Saudável":** a interface nunca deve afirmar que um workload está "saudável". Deve usar terminologia fiel ao Kubernetes (`Pronto (K8s)`) e informar explicitamente que prontidão reflete apenas o estado reportado pelo kubelet, sinalizando containers sem `readinessProbe` (caso do `fake-shop`).

## 5. Critérios de Aceite

1. A aplicação sobe localmente lendo apenas o `current-context` do kubeconfig e exibe os workloads reais `kube-news` e `fake-shop` em namespaces separados.
2. Filtro por namespace e busca por nome funcionam sem perder estado durante o polling de 30s.
3. Os três cenários de falha de ambiente são tratados com mensagens claras ao operador, sem tela em branco e sem stack trace.
4. A restrição somente leitura é verificável no código, em teste automatizado e no manifesto RBAC de referência.

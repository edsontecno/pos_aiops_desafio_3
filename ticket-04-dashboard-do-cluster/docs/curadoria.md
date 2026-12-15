# Curadoria — Ticket 04 (Dashboard do Cluster)

Este documento consolida a revisão crítica da especificação, dos desvios de entendimento do agente durante o ciclo de desenvolvimento e a justificativa estendida de cada decisão arquitetural em aberto.

---

## 1. Onde a spec precisou ser corrigida durante a implementação

- **Fallback de listagem de namespaces (**`403 Forbidden`**):** na exploração inicial, o fluxo previa apenas um `selectbox` populado por `list_namespace`. Antes de congelar a spec, foi necessário adicionar o fallback explícito para o namespace do `current-context` + campo de texto manual, evitando travamento total em perfis `platform-ro` sem permissão cluster-wide em `namespaces`.
- **Semântica de prontidão sem** `readinessProbe`**:** o requisito original citava apenas que _"pronto não significa saudável"_ (`fake-shop`). A spec foi refinada para também inspecionar `Pod.spec.containers[].readinessProbe` e sinalizar na interface quando o container não declara probe de prontidão.
- **Credencial expirada com certificado cliente:** a spec (`k8s-readonly-client`) manda classificar credencial expirada como `AUTH_EXPIRED`, e a implementação só faz isso para resposta `401` da API. Um certificado cliente expirado tende a falhar antes da resposta HTTP, na negociação TLS; nesse caso o erro é encapsulado em `MaxRetryError` e classificado como `UNREACHABLE` por `classify_k8s_error` em `k8s/client.py`. Esse comportamento não foi reproduzido no ambiente, porque a evidência 3.2 usou token inválido para obter `401`. Fica registrado como limitação conhecida; não foi corrigido nesta fatia.

---

## 2. O que o agente entendeu diferente do que foi escrito

- **Fluxo do comando** `/opsx-propose` **vs captura direta no** `/opsx-explore`**:** ao confirmar a criação da change durante o `/opsx-explore`, o agente executou diretamente a sequência de criação dos artefatos (`openspec new change`, `status`, `instructions`) sem invocar o comando `/opsx-propose` em si — produzindo os mesmos artefatos validados, mas gerando dúvida se o comando havia sido executado.

---

## 3. Justificativa Estendida das Decisões em Aberto

Cada decisão abaixo compara o caminho escolhido com pelo menos duas alternativas descartadas, destacando o que se ganha e o que se perde em cada opção. Os registros formais completos vivem em `docs/adrs/`.

### 3.1 Linguagem e Stack — [ADR-001](adrs/001-linguagem-e-stack.md)

- **Escolhido:** **Python + Streamlit** em projeto único.
  - **O que se ganha:** alta aderência ao repertório de times de infraestrutura/SRE; um único processo e repositório sem pipeline de build frontend; componentes nativos para tabelas, filtros e polling (`@st.fragment(run_every="30s")`).
  - **O que se perde:** menor controle fino de layout/CSS em comparação a uma SPA dedicada; necessidade de isolar chamadas de rede dentro de fragmentos para evitar reexecuções desnecessárias.
- **Descartado 1:** **Go +** `net/http` **+ HTML/HTMX**.
  - **O que se ganha:** binário único sem runtime, integração nativa com `client-go` e baixíssimo consumo de memória.
  - **O que se perde:** maior boilerplate de templates HTML/handlers e barreira maior de manutenção para membros do time que não programam em Go diariamente.
- **Descartado 2:** **FastAPI (Python) + React/TypeScript**.
  - **O que se ganha:** separação estrita backend/frontend e liberdade total de interface.
  - **O que se perde:** dois ecossistemas (Python + Node/npm), build frontend e maior custo de manutenção para uma ferramenta local de triagem rápida.

### 3.2 Comunicação com a API do Kubernetes — [ADR-002](adrs/002-comunicacao-api-k8s.md)

- **Escolhido:** **Cliente oficial Python (**`kubernetes`**)** encapsulado em `K8sReadOnlyClient`.
  - **O que se ganha:** suporte oficial ao `kubeconfig` (mTLS, bearer tokens, `exec` plugins), tipagem de recursos e exceções estruturadas (`ApiException` com códigos `401`/`403` exatos).
  - **O que se perde:** dependência externa e necessidade de encapsulamento + teste de guarda para garantir restrição somente leitura.
- **Descartado 1:** `kubectl` **como subprocesso**.
  - **O que se ganha:** zero biblioteca cliente; comportamento idêntico ao CLI do operador.
  - **O que se perde:** overhead de spawn de múltiplos processos por ciclo de polling, dependência do binário no `PATH` e parsing frágil de `stderr` para classificar erros.
- **Descartado 2:** **HTTP direto (**`requests`**/**`httpx`**) contra o apiserver**.
  - **O que se ganha:** controle total sobre requisições e menos dependências pesadas.
  - **O que se perde:** necessidade de reimplementar parsing de `kubeconfig`, CA/mTLS e plugins de autenticação, elevando risco de bugs de segurança.

### 3.3 Estratégia de Atualização da Tela — [ADR-003](adrs/003-estrategia-atualizacao.md)

- **Escolhido:** **Polling em intervalo fixo de 30s** (`@st.fragment(run_every="30s")`) + botão de atualização manual.
  - **O que se ganha:** carga mínima e previsível no `kube-apiserver` (5–6 `LIST` leves em 1 namespace a cada 30s), implementação simples e degradação natural em falhas.
  - **O que se perde:** atraso de até 30s para eventos espontâneos (mitigado pelo botão manual).
- **Descartado 1:** **Consulta sob demanda apenas**.
  - **O que se ganha:** menor carga possível no `kube-apiserver` e simplicidade máxima.
  - **O que se perde:** obriga refresh manual constante durante incidentes ativos.
- **Descartado 2:** **Watch / Informers em tempo real**.
  - **O que se ganha:** atualização quase instantânea após o `LIST` inicial.
  - **O que se perde:** complexidade de conexões long-lived, reconexão em `410 Gone`, cache concorrente e sincronização com o modelo de execução do Streamlit.

### 3.4 Fonte dos Endpoints — [ADR-004](adrs/004-fonte-endpoints.md)

- **Escolhido:** `EndpointSlice` **(**`discovery.k8s.io/v1`**)**, agrupado por `kubernetes.io/service-name`.
  - **O que se ganha:** API moderna e GA (Kubernetes 1.21+), maior longevidade do código e sinais explícitos de prontidão por endpoint (`conditions.ready`).
  - **O que se perde:** exige permissão RBAC em `discovery.k8s.io/endpointslices`, que pode não existir em perfis legados (mitigado pelo isolamento de `403` e `docs/rbac-readonly.yaml`).
- **Descartado 1:** `Endpoints` **(**`v1` **legado)**.
  - **O que se ganha:** mapeamento 1:1 por nome do `Service` e presença comum em RBACs antigos.
  - **O que se perde:** API oficialmente depreciada no Kubernetes, reduzindo a vida útil da implementação.
- **Descartado 2:** **Híbrido (**`EndpointSlice` **com fallback para** `Endpoints`**)**.
  - **O que se ganha:** compatibilidade automática com RBACs que só liberam `v1/Endpoints`.
  - **O que se perde:** dobra a lógica de normalização, testes e tratamento de erros na primeira fatia.

### 3.5 Recorte da Primeira Fatia — [ADR-005](adrs/005-recorte-primeira-fatia.md)

- **Escolhido:** **Escopo mínimo fiel ao** `descricao.md` (Namespaces, Pods, Deployments, Services+EndpointSlices, Events, filtro por namespace com fallback em `403`, busca por nome, polling 30s, 3 cenários de falha e garantia somente leitura).
  - **O que se ganha:** entrega rápida, foco em confiabilidade, semântica honesta de prontidão e validação completa contra `kube-news` e `fake-shop`.
  - **O que se perde:** investigações profundas (logs, YAML, métricas) seguem no terminal.
- **Descartado 1:** **Incluir logs de pods e visualização de YAML na primeira fatia**.
  - **O que se ganha:** reduz ainda mais idas ao terminal.
  - **O que se perde:** amplia escopo RBAC (`pods/log`), risco de expor segredos em tela e atrasa validação do núcleo.
- **Descartado 2:** **Incluir métricas de CPU/Memória (**`metrics-server`**) na primeira fatia**.
  - **O que se ganha:** correlação visual rápida de saturação com `OOMKilled`.
  - **O que se perde:** cria dependência opcional (`metrics-server`) nem sempre disponível em clusters locais/dev.

# Evidências de Execução — Ticket 04

Este documento reúne as evidências de funcionamento da aplicação contra um cluster real acessível pelo `kubeconfig` local (cluster `kind-nyx-test`), incluindo os três cenários de falha de ambiente exigidos.

Os prints estão em [`prints/`](prints/).

---

## 1. Testes Automatizados

Comando executado na raiz do projeto:

```bash
pytest -v
```

![Saída do pytest -v: 10 testes passando](prints/testes.png)

Resultado: **10 passed**, cobrindo:

- `tests/test_models.py`: normalização defensiva (campos ausentes, `CrashLoopBackOff`/`OOMKilled`, ausência de `readinessProbe`, `Service` sem `EndpointSlice`, ordenação de Events).
- `tests/test_client.py`: classificação tipada dos cenários de falha (`UNREACHABLE`, `AUTH_EXPIRED`, `FORBIDDEN` parcial e `FORBIDDEN` em namespaces).
- `tests/test_readonly_guard.py`: guarda estática contra métodos de escrita do SDK Kubernetes.

---

## 2. Execução contra o Cluster Real (`kube-news` e `fake-shop`)

Subida dos workloads em namespaces separados e execução da aplicação contra o `current-context`:

```bash
./scripts/manifests.sh apply
streamlit run app.py
```

### 2.1 Linha de base: namespace `default` (sem workloads de teste)

![Dashboard no namespace default](prints/Dashboard-do-Cluster-Kubernetes-Somente-Leitura--12-15-2026_02_10_PM.png)

Contexto `kind-nyx-test` identificado no cabeçalho. O único Service listado é o `kubernetes` do próprio cluster, com endpoints ativos (`Com endpoints (1)`), o que valida a leitura de `EndpointSlice`.

### 2.2 Namespace `fake-shop-dev`

![Dashboard no namespace fake-shop-dev](prints/Dashboard-do-Cluster-Kubernetes-Somente-Leitura--12-15-2026_02_11_PM.png)

Observações:

- Deployment `fake-shop` com `0/1` prontas, condição `Available = False`.
- Pod em `Pending` com motivo `ErrImagePull`, `Prontidão (K8s)` como `Não pronto`.
- Service `fake-shop` com `Sem endpoints (0)`, já que o Pod não ficou pronto.
- Eventos recentes mostram `Failed`/`BackOff` com `ImagePullBackOff` ao puxar `registry.metacortex.io/fake-shop/fake-shop:1.0.0`.
- Nota de `Pronto (K8s)` visível no bloco de Pods, conforme a regra de semântica de prontidão.

### 2.3 Namespace `kube-news-dev`

![Dashboard no namespace kube-news-dev](prints/Dashboard-do-Cluster-Kubernetes-Somente-Leitura--12-15-2026_02_12_PM.png)

Observações:

- Deployment `kube-news` com `0/1` prontas, mensagem `Deployment does not have minimum availability`.
- Pod em `Pending` com motivo `ImagePullBackOff`.
- Service `kube-news` com `Sem endpoints (0)`.
- Eventos recentes com o mesmo padrão de `ImagePullBackOff` ao puxar `registry.metacortex.io/kube-news/kube-news:1.0.0`.

Os dois workloads não ficam prontos porque as imagens do registro `registry.metacortex.io` não são acessíveis a partir do cluster de teste. Isso é um comportamento real do ambiente e serve de exemplo para a triagem, não um defeito da aplicação.

---

## 3. Cenários de Falha do Ambiente

### 3.1 Cluster inacessível (`UNREACHABLE`)

- **Como reproduzir:** cópia do kubeconfig em `/tmp` com o `server` do cluster `kind-nyx-test` apontado para `https://127.0.0.1:1` (porta fechada). A aplicação foi executada com `KUBECONFIG` apontando para essa cópia, sem alterar o kubeconfig original.
- **Comportamento observado:** banner **"Cluster inacessível (`kind-nyx-test`)"** no seletor de namespace e em cada bloco (Deployments, Pods, Services e Eventos). Cabeçalho do contexto continua visível. Sem tela em branco nem stack trace.

![Cenário 3.1: cluster inacessível](prints/cluster%20inacessivel.png)

### 3.2 Credencial expirada ou inválida (`AUTH_EXPIRED`)

- **Como reproduzir:** cópia do kubeconfig em `/tmp` em que o usuário do `current-context` perde o certificado cliente e passa a usar um token inválido. Antes de subir a aplicação, `kubectl get namespaces` com essa cópia retornou `Unauthorized` (401).
- **Comportamento observado:** banner **"Credencial expirada (`kind-nyx-test`)"** com a orientação para renovar o login. Mensagem exibida em cada bloco. Sem tela em branco nem stack trace.

![Cenário 3.2: credencial expirada](prints/credencial%20expirada.png)

> **Achado para a curadoria:** a credencial foi simulada com token inválido, e não com certificado cliente expirado. Com certificado expirado, a falha de TLS tende a ser encapsulada em `MaxRetryError` e classificada como `UNREACHABLE` por `classify_k8s_error` em `k8s/client.py`, e não como `AUTH_EXPIRED`. O comportamento real com certificado expirado não foi reproduzido neste ambiente.

### 3.3 Permissão negada parcial (`403 Forbidden`)

- **Como reproduzir:** foi criada, no cluster de teste, uma service account `dashboard-ro-noevents` no namespace `kube-news-dev`, vinculada por `RoleBinding` (não `ClusterRoleBinding`) a um ClusterRole derivado de [`docs/rbac-readonly.yaml`](rbac-readonly.yaml) sem a permissão de `events`. Um token dessa service account foi colocado em uma cópia do kubeconfig com `namespace: kube-news-dev`.
- **Verificação com `kubectl` antes da aplicação:** `namespaces` e `events` retornaram `Forbidden`; `pods`, `deployments`, `services` e `endpointslices` funcionaram.
- **Comportamento observado:**
  - Aviso **"Sem permissão (403) para listar namespaces"**, com fallback para `kube-news-dev` e campo **Namespace (entrada manual)** preenchido.
  - Aviso isolado **"Permissão negada (403)"** no bloco de Eventos Recentes.
  - Deployments, Pods e Services continuam exibindo dados normalmente.

![Cenário 3.3: permissão parcial 403](prints/sem%20permiss%C3%A3o.png)

Os recursos de teste (service account, `RoleBinding` e ClusterRoles) foram removidos ao final da coleta.

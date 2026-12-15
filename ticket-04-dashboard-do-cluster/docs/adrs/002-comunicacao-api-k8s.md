# ADR-002: Comunicação com a API do Kubernetes

- **Status:** Aceito
- **Data:** 2026-12-15

## Contexto

A aplicação precisa ler o `current-context` do kubeconfig local, lidar com autenticação (certificados cliente, tokens, exec plugins) e distinguir com precisão falhas de rede, `401 Unauthorized` e `403 Forbidden`.

## Decisão

Utilizar o **cliente oficial do Kubernetes para Python** (`kubernetes`: `CoreV1Api`, `AppsV1Api`, `DiscoveryV1Api`), encapsulado atrás de uma fachada estritamente somente leitura (`K8sReadOnlyClient`).

## Alternativas Consideradas

### 1. Cliente oficial Python `kubernetes` (Escolhida)
- **O que se ganha:** parsing oficial do kubeconfig (incluindo mTLS, tokens e `exec` auth), objetos tipados para `Pod`, `Deployment`, `Service`, `EndpointSlice` e `Event`, e exceções estruturadas (`ApiException` com código HTTP exato `401`/`403`) que facilitam o tratamento gracioso de erros.
- **O que se perde:** dependência externa mantida pela comunidade Kubernetes e necessidade de encapsular o cliente para garantir restrição somente leitura (já que o SDK expõe métodos de escrita).

### 2. `kubectl` como subprocesso (Descartada)
- **O que se ganha:** zero biblioteca cliente de Kubernetes; herda 100% do comportamento exato do `kubectl` instalado na máquina.
- **O que se perde:** custo de spawn de múltiplos processos por ciclo de polling; dependência de ter o binário `kubectl` no `PATH`; parsing frágil de `stderr` para diferenciar `401`, `403` e timeout de rede.

### 3. HTTP direto com `requests`/`httpx` contra o apiserver (Descartada)
- **O que se ganha:** controle total sobre requisições HTTP e payloads JSON crus, com menos dependências.
- **O que se perde:** exige reimplementar parsing de kubeconfig, certificados CA/mTLS, bearer tokens e plugins `exec` (como AWS/GCP/OIDC), introduzindo alto risco de bugs de segurança e incompatibilidade.

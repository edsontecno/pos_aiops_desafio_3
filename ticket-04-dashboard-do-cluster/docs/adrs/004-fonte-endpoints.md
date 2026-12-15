# ADR-004: Fonte de Endpoints (`EndpointSlice` vs `Endpoints`)

- **Status:** Aceito
- **Data:** 2026-12-15

## Contexto

Na API do Kubernetes, `Service` e os endereços de destino são objetos separados. O recurso legado `v1/Endpoints` foi depreciado em favor de `discovery.k8s.io/v1/EndpointSlice`.

## Decisão

Consumir **`EndpointSlice`** (`discovery.k8s.io/v1`), associando cada slice ao respectivo `Service` pela label padrão `kubernetes.io/service-name` e tratando ausência do campo `endpoints` como `0` endereços prontos.

## Alternativas Consideradas

### 1. `EndpointSlice` (`discovery.k8s.io/v1`) (Escolhida)
- **O que se ganha:** API estável e moderna (GA desde Kubernetes 1.21), alinhada ao futuro do Kubernetes sem risco de remoção; escala melhor em services com muitos pods e traz condições explícitas por endpoint (`ready`, `serving`, `terminating`).
- **O que se perde:** exige permissão RBAC no grupo `discovery.k8s.io` (`endpointslices`), que pode faltar em perfis RBAC muito antigos (mitigado pelo isolamento de erro `403` e documentação em `docs/rbac-readonly.yaml`).

### 2. `Endpoints` (`v1` legado) (Descartada)
- **O que se ganha:** mapeamento 1:1 pelo mesmo `metadata.name` do `Service` e presente em quase todo RBAC legado do grupo core `""`.
- **O que se perde:** recurso oficialmente depreciado no Kubernetes; reduz a longevidade do código e ignora sinais mais ricos de prontidão do `EndpointSlice`.

### 3. Estratégia híbrida (`EndpointSlice` com fallback automático para `Endpoints`) (Descartada)
- **O que se ganha:** resiliência caso um cluster/RBAC permita apenas `Endpoints`.
- **O que se perde:** dobra a lógica de normalização, testes e tratamento de erros na primeira fatia para cobrir um cenário legado que já é tratado de forma clara pelo aviso de `403 Forbidden`.

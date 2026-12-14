# Triagem: aplicação `nyx-api` fora do ar (`OOMKilled`)

**Data:** 14/12/2026
**Contexto:** `kind-nyx-test`
**Namespace:** `nyx-prod`

**Status:** Causa identificada
**Escopo:** Deployment `nyx-api`, Pods `nyx-api-7665bb6885-9rkwh` e `nyx-api-7665bb6885-z6wzz`, Service `nyx-api`. Incidente ativo nos últimos ~11 minutos.
**Sintoma:** Aplicação fora do ar. Deployment `nyx-api` com `0/2` réplicas disponíveis e Service `nyx-api` sem endpoints.
**Camadas verificadas:** Status ✔ · Events ✔ · Spec/Config ✔ · Logs ✘ (causa já explicada por Status, Events e Spec)

## Evidências

- **Status (`kubectl_get` de pods, deployments e endpoints em `nyx-prod`):** as duas réplicas do Deployment `nyx-api` estão `0/1` com status `OOMKilled` e `7` restarts em 11 minutos. O Service `nyx-api` não tem endpoints. O Pod `nyx-postgres` está `1/1 Running`.
- **Status do container (`kubectl_describe pod nyx-api-7665bb6885-9rkwh`):** o container `api` (imagem `fabricioveronez/kube-news:v1`) encerra cerca de 1 segundo após iniciar (`Started: 16:10:47`, `Finished: 16:10:48`), com `Reason: OOMKilled` e `Exit Code: 137`. O `Last State` mostra o mesmo padrão.
- **Events (`kubectl_describe pod nyx-api-7665bb6885-9rkwh`):** `Warning BackOff`, com a mensagem `Back-off restarting failed container api`.
- **Spec (`kubectl_describe pod nyx-api-7665bb6885-9rkwh`):** o container `api` tem `requests.memory: 16Mi` e `limits.memory: 24Mi`.
- **Node (`kubectl_describe node nyx-test-control-plane`):** `Ready: True`, sem `MemoryPressure`, `DiskPressure` ou `PIDPressure`. Capacidade de ~32 GiB de memória, com apenas ~1% alocado (`322Mi` de requests e `388Mi` de limits).

## Causa raiz

Limite de memória insuficiente (`24Mi`) no container `api` do Deployment `nyx-api`. O processo excede o limite logo na inicialização (~1 segundo) e é encerrado pelo kernel com `OOMKilled` (`Exit Code 137`). Por isso os pods não ficam `Ready`, e o Service `nyx-api` fica sem endpoints.

## Descartado

- **Pressão de recursos no node `nyx-test-control-plane`:** sem pressão de memória, disco ou PIDs, com ampla folga.
- **Banco de dados `nyx-postgres`:** `1/1 Running`, `0` restarts, endpoint `10.244.0.5:5432` ativo.
- **Falha no pull da imagem:** `fabricioveronez/kube-news:v1` foi baixada com sucesso.
- **Seletor incorreto no Service `nyx-api`:** `app=nyx-api` bate com as labels dos pods. A falta de endpoints é consequência de os pods não estarem `Ready`.

## Próximo passo sugerido (não executado)

- Ajustar `resources.requests.memory` e `resources.limits.memory` do container `api` no Deployment `nyx-api` (namespace `nyx-prod`) para um valor compatível com a aplicação. Como referência inicial, avaliar `128Mi` a `256Mi`. Validar depois que os pods estabilizam e que o Service `nyx-api` recebe endpoints.
- Em paralelo, migrar a variável `DB_PASSWORD`, que hoje está definida diretamente na spec do Pod, para um `Secret` referenciado via `secretKeyRef`. Isso não faz parte da correção do incidente, mas reduz a exposição de credenciais.

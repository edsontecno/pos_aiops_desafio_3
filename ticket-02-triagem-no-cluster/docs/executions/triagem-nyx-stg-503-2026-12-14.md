# Triagem: `kube-news` (`nyx-api`) retornando 503 no `nyx-stg`

**Data:** 14/12/2026
**Contexto:** não registrado na triagem (node `nyx-test-control-plane`)
**Namespace:** `nyx-stg`

**Status:** Causa identificada
**Escopo:** Service `nyx-api`, Endpoints `nyx-api`, Deployment `nyx-api` (ReplicaSet `nyx-api-656fb754c7`, Pods `nyx-api-656fb754c7-89vhk` e `nyx-api-656fb754c7-dds56`, imagem `fabricioveronez/kube-news:v1`). Horário aproximado: 16:18 (UTC-3).
**Sintoma:** A aplicação `kube-news` está de pé e saudável, mas responde HTTP 503 para chamadas externas e ninguém consegue alcançá-la.
**Camadas verificadas:** Status ✔ · Events ✔ · Spec/Config ✔ · Logs ✘ (não necessários, pois o cruzamento entre Service, Endpoints e labels dos Pods já explicou a falha)

## Evidências

- **Service (`kubectl_describe service nyx-api`):** `Selector: app=nyx-api`, `Port: 80/TCP`, `TargetPort: 8080/TCP` e campo `Endpoints` vazio.
- **Endpoints (`kubectl_describe endpoints nyx-api`):** `Subsets` vazio, ou seja, nenhum backend associado ao Service.
- **Pod (`kubectl_describe pod nyx-api-656fb754c7-89vhk`):** label `app=nyxapi` (sem hífen), `Status: Running`, `Ready: True`, `ContainersReady: True`, container `api` escutando em `8080/TCP`. As probes `/health` (liveness) e `/ready` (readiness) estão configuradas na porta 8080.
- **Pods (`kubectl_get pods`):** as duas réplicas `nyx-api-656fb754c7-89vhk` e `nyx-api-656fb754c7-dds56` estão `Running`. O Pod `nyx-postgres-5f5f4d5847-kr4xl` também está `Running`.
- **Events (`kubectl_get events`):** nenhum evento de falha de scheduling, pull ou probe no namespace. Há apenas `Warning BackOff` no Pod `nyx-api-656fb754c7-dds56` (há cerca de 50 segundos), com `Back-off restarting failed container api`. Esse evento não está ligado ao 503.
- **NetworkPolicy e Ingress:** `kubectl_get` não retornou nenhum objeto nos dois tipos no namespace `nyx-stg`.

## Causa raiz

Divergência entre o seletor do Service `nyx-api` (`app=nyx-api`) e a label dos Pods criados pelo Deployment `nyx-api` (`app=nyxapi`, sem hífen). Sem correspondência de labels, o endpoint controller não popula `Endpoints/nyx-api`. Como o Service não tem backend, o tráfego roteado a ele não chega aos Pods, e o cliente externo recebe 503, mesmo com os Pods saudáveis e `Ready`.

## Descartado

- **Saúde da aplicação e porta do container:** os Pods estão `Running` e `Ready`, e a porta do container (`8080/TCP`) coincide com o `TargetPort` do Service.
- **NetworkPolicy:** nenhuma encontrada no namespace `nyx-stg`.
- **Ingress:** nenhum encontrado no namespace `nyx-stg`.
- **Banco de dados `nyx-postgres`:** Pod `Running`. Não é a causa deste sintoma.

## Próximo passo sugerido (não executado)

- Alinhar o seletor do Service `nyx-api` com a label dos Pods, ou a label do template do Deployment com o seletor do Service. Como o `spec.selector` de um Deployment é imutável, a alteração mais segura é ajustar o Service (`spec.selector.app: nyxapi`) ou corrigir o manifesto no GitOps para que o template use `app: nyx-api`, seguido de rollout.
- Confirmar o manifesto de origem em `manifest/nyx-stg.yml` antes de aplicar a mudança, já que as labels divergentes podem estar definidas lá.
- Validar com `kubectl get endpoints nyx-api -n nyx-stg` que os IPs dos Pods aparecem na porta `8080`, e repetir a chamada externa ao Service.
- Investigar separadamente o `Warning BackOff` no Pod `nyx-api-656fb754c7-dds56`, que não explica este 503, mas indica reinício do container.

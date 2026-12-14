# Triagem: loja `orion-web` fora do ar após deploy da tag `v1.14.2` (`ImagePullBackOff`)

**Data:** 14/12/2026
**Node:** `nyx-test-control-plane`
**Namespace:** `orion-stg`

**Status:** Causa identificada
**Escopo:** Deployment `orion-web` (ReplicaSet `orion-web-67888d986c`, 3 Pods `orion-web-67888d986c-6lcd5`, `orion-web-67888d986c-mzjqz` e `orion-web-67888d986c-vnw69`). Rollout iniciado em `14/12/2026 16:14:52 -0300`.
**Sintoma:** A loja `fake-shop` parou após a publicação da tag nova. O deploy foi aplicado, mas os Pods não foram substituídos. Deployment `orion-web` com `0/3` réplicas disponíveis.
**Camadas verificadas:** Status ✔ · Events ✔ · Spec/Config ✔ · Logs ✘ (os containers nunca iniciaram, por falha no pull da imagem)

## Evidências

- **Status (`kubectl_get` de deployments, replicasets e pods em `orion-stg`):** `orion-web` com `0/3` disponíveis. Os 3 Pods novos estão `0/1` com status `ErrImagePull` / `ImagePullBackOff` e `0` restarts. O `orion-postgres` está `1/1 Running`.
- **Status do Deployment (`kubectl_describe deployment orion-web`):** `Available=False` (`MinimumReplicasUnavailable`) e `Progressing=True` (`ReplicaSetUpdated`). Não há ReplicaSet antigo, então não existe versão anterior em execução.
- **Spec (`kubectl_describe`):** o container `web` usa a imagem `fabricioveronez/fake-shop:v1.14.2`.
- **Events do Pod (`kubectl_describe pod orion-web-67888d986c-vnw69`):**
  - `Normal Scheduled`: agendado em `nyx-test-control-plane`.
  - `Warning Failed` (3x): `Failed to pull image "fabricioveronez/fake-shop:v1.14.2": rpc error: code = NotFound desc = failed to pull and unpack image "docker.io/fabricioveronez/fake-shop:v1.14.2": ... not found`.
  - `Warning Failed`: `Error: ErrImagePull`, depois `Error: ImagePullBackOff`.

## Causa raiz

A imagem `docker.io/fabricioveronez/fake-shop:v1.14.2`, referenciada pelo Deployment `orion-web`, não foi encontrada no registry (`code = NotFound`). Sem a imagem, o `kubelet` não consegue criar o container, e os Pods ficam presos em `ImagePullBackOff`. Como o rollout não ficou disponível, o Deployment não substituiu os Pods antigos, o que é consistente com o sintoma de "o pod nunca foi substituído".

Hipótese a confirmar fora do cluster: a tag `v1.14.2` foi anunciada no release, mas não foi publicada no Docker Hub, ou o nome/tag no manifesto está divergente do que foi publicado.

## Descartado

- **Agendamento ou recursos do node:** `PodScheduled=True` em `nyx-test-control-plane`, sem erro de `FailedScheduling`.
- **Banco de dados `orion-postgres`:** `1/1 Running`, `0` restarts.
- **Crash da aplicação:** o container `web` nunca chegou a iniciar, portanto não há logs de aplicação a analisar.
- **Rollout de versão anterior preso:** não há ReplicaSet antigo com Pods em execução. A loja está indisponível porque nenhum Pod novo ficou pronto.

## Próximo passo sugerido (não executado)

1. Confirmar no Docker Hub (`fabricioveronez/fake-shop`) se a tag `v1.14.2` existe e se o nome da imagem está correto. Verificar também a pipeline de release que publicou a tag.
2. Corrigir a referência da imagem no Deployment `orion-web` (`orion-stg`) para uma tag publicada, ou publicar a `v1.14.2` no registry. Depois, validar que os 3 Pods ficam `Ready` e que o rollout conclui.
3. Em paralelo, migrar a variável `DB_PASSWORD`, que hoje está definida diretamente na spec do Deployment, para um `Secret` referenciado via `secretKeyRef`. Isso não faz parte da correção do incidente, mas reduz a exposição de credenciais.

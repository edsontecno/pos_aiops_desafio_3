# Observação das Skills — Ticket 04

Registro do que os chats deste repositório mostram sobre as skills `metacortex-manifests` (Ticket 01) e `triagem-alertas-k8s` (Ticket 02). As fontes são os transcripts locais, não a memória do agente.

---

## 1. Skills instaladas neste repositório

- `metacortex-manifests`**:** `.cursor/skills/metacortex-manifests/SKILL.md`
- `triagem-alertas-k8s`**:** `.cursor/skills/triagem-alertas-k8s/SKILL.md`

---

## 2. `metacortex-manifests` — criação dos manifests

Fonte: [Manifests kube-news e fake-shop](0c6fb46a-1bc0-4777-8082-14481802e634), em 15/12/2026 por volta das 11:44 (UTC-3).

| Dimensão                             | O que aconteceu                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Disparou sozinha?**                | Não. O pedido começou com `/metacortex-manifests`. O transcript marca a skill como anexada manualmente (`manually_attached_skills`).                                                                                                                                                                                                                                                                           |
| **Precisou chamar manualmente?**     | Sim. Esse foi o único chat deste repositório em que a skill entrou. Nos chats de exploração, de `/opsx-apply` e de evidências ela não foi anexada.                                                                                                                                                                                                                                                             |
| **Apareceu onde não devia?**         | Não. Só atuou no pedido de gerar manifests.                                                                                                                                                                                                                                                                                                                                                                    |
| **O que precisou ser dito de novo?** | Uma rodada, não várias. A skill recusou inferir cliente, ambiente, componente e tag, mesmo com os dois projetos já nomeados no pedido. A resposta foi: namespaces `kube-news` e `fake-shop`, ambiente `dev`, tag `1.0.0`, destino `manifests`. O typo "kube-news w fake-shop" foi entendido como os dois projetos. Time dono e runbook não foram informados e ficaram como pendência em `manifests/README.md`. |

Pedido original:

```text
/metacortex-manifests crie manifesto do kube-news w fake-shop. crie um script que rode o apply e delete para facilitar
```

Resultado registrado naquele chat: manifests em `manifests/kube-news/` e `manifests/fake-shop/` (namespace `*-dev`, imagem `registry.metacortex.io/...:1.0.0`), mais `scripts/manifests.sh`, com `trivy config` e `check_manifests.py`.

No [Apply do dashboard](85b09111-bdf4-4227-853b-3ff20397c2a8), o agente só executou `./scripts/manifests.sh apply`. A skill de manifests não voltou a disparar nessa aplicação.

---

## 3. `triagem-alertas-k8s` — durante este ticket

| Dimensão                            | O que aconteceu                                                                                                                                                                                                                  |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Disparou sozinha?**               | Não, nos chats deste repositório. A descrição da skill cita `ImagePullBackOff`, `CrashLoopBackOff` e `OOMKilled`, e esses sintomas apareceram ao aplicar os manifests e ao discutir a tela. Mesmo assim a skill não foi anexada. |
| **Precisou chamar manualmente?**    | Não houve chamada manual neste ticket. Nenhum transcript daqui tem `triagem-alertas` anexada.                                                                                                                                    |
| **Apareceu onde não devia?**        | Não. Ela simplesmente não entrou.                                                                                                                                                                                                |
| **O que precisou ser reexplicado?** | Nada neste ticket, porque ela não participou da geração dos manifests nem da implementação do dashboard.                                                                                                                         |

O uso real dessa skill está no repositório do Ticket 02 (14/12/2026), fora deste chat. Aqui ela permaneceu instalada e inativa.

---

## 4. Leitura para o entregável

- A skill que cria manifesto só rodou quando foi chamada pelo nome. Não inferiu os quatro dados obrigatórios e parou uma vez para perguntá-los.
- A skill de triagem não competiu com a de manifests e também não assumiu o `ImagePullBackOff` visto no cluster durante o `/opsx-apply`.

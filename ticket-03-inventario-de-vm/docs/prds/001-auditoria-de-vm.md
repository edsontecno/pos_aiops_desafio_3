---
prd_number: "001"
status: rascunho
priority: alta
created: 2026-12-15
depends_on: []
references:
  - "[Baseline do parque](../regras/baseline.yml)"
  - "[Template do laudo JSON](../templates/template.json)"
  - "[Template do laudo Markdown](../templates/template.md)"
  - "[ADR 001: CLI em Python 3 e OpenSSH somente leitura](../adrs/001-python-openssh-somente-leitura.md)"
---

# PRD 001: Auditoria de uma VM contra o baseline do parque

## 1. Contexto

- **Produto/área:** Inventário do parque de VMs. O Roster é a lista que deveria dizer o que cada máquina é e se ela está no padrão.
- **Estado atual:** O Roster é mantido à mão e está desatualizado. Hosts mudaram de papel, agentes foram instalados e nunca registrados, chaves SSH ficaram para trás. Quem opera não consegue dizer, para uma VM apontada, se ela está no padrão.
- **Problema:** Sem um laudo repetível de uma VM, qualquer conta do parque continua opinião. A primeira peça do substituto é essa: apontar uma VM, ler o estado real e comparar com o baseline.

> Ponteiro técnico: linguagem, canal SSH e falha de coleta estão no [ADR 001](../adrs/001-python-openssh-somente-leitura.md). Este PRD fixa o que o laudo contém e como cada regra é julgada. O padrão esperado está em [baseline.yml](../regras/baseline.yml) (`versao: 1`).

## 2. Solução Proposta

### Visão de produto

- Quem opera, na própria máquina, indica endereço, usuário e chave privada e recebe o laudo de uma VM contra o baseline.
- A VM não ganha agente, pacote, arquivo nem correção. A ferramenta só lê.
- O laudo separa o que está conforme, o que desvia (com a severidade do baseline) e o que não pôde ser verificado.
- A mesma execução serve para a pessoa ler e para um pipeline decidir, sem confundir host fora do padrão, laudo incompleto e host que nem foi auditado.

### Decisões de produto

1. Uma execução audita uma VM. Contar o parque fica com quem juntar vários laudos.
2. A execução roda na máquina de quem opera. As VMs não têm agente, e nenhum será instalado para isso.
3. A entrada da conexão é o endereço, o usuário e a chave privada. O baseline padrão é `docs/regras/baseline.yml`.
4. Cada regra do baseline recebe um veredito: `conforme`, `desvio` ou `nao_verificado`. A severidade do baseline acompanha só o desvio.
5. Uma execução concluída grava os dois laudos, JSON e Markdown, nos templates do repositório.
6. Duas execuções seguidas, com o host no mesmo estado, devolvem o mesmo resultado. Só o instante da coleta muda.
7. A chave privada é credencial e não aparece na saída, no log nem em mensagem de erro.
8. O código de saída distingue padrão cumprido, fora do padrão, laudo incompleto e falha em auditar.

### Fora do escopo

- **Varrer o parque ou ler o Roster como lista de alvos.** Esta peça audita o endereço que o operador indicou.
- **Instalar agente, pacote ou qualquer artefato na VM.**
- **Corrigir desvio** (desligar swap, fechar porta, ajustar SSH, trocar chave).
- **Atualizar o Roster** com o que foi encontrado.
- **Comparar laudos ao longo do tempo.** A segunda execução prova repetição, não histórico de drift.
- **Elevar privilégio** quando a sessão não consegue ler um fato. A regra fica `nao_verificado`.

## 3. Funcionalidades

### US01: Obter o laudo de conformidade de uma VM

Como operador do parque, quero apontar uma VM e receber o que ela é de fato e o veredito de cada regra do baseline, para saber se aquela máquina está no padrão sem depender do Roster.

**Rules:**

- Uma execução recebe endereço, usuário e chave privada, conecta por SSH, lê o estado do host e compara com o baseline. A porta padrão é 22 e a conexão é direta, sem salto.
- Nada é instalado, escrito ou corrigido no host auditado.
- O laudo identifica o endereço usado na conexão, o hostname reportado pelo próprio host e o instante da coleta, em UTC, pelo relógio de quem opera.
- O laudo traz: distribuição e versão do sistema; versão do kernel em execução; unidades ativas, distinguindo `service` de `socket`; swap habilitado e, se estiver, o tamanho; cada porta em escuta com número, bind e processo dono; quantidade e identificação das chaves SSH autorizadas; login de root pela configuração efetiva (a que vale, não a escrita no arquivo); se o relógio está sincronizado e por qual mecanismo.
- Entram na coleta as unidades ativas dos tipos `service` e `socket`. Outros tipos não mudam veredito.
- As onze regras são julgadas uma a uma. Vários itens falhos na mesma regra continuam sendo um desvio só; o encontrado lista todos.
- `so.distribuicao` conforme quando a distribuição é `ubuntu`. Severidade alto.
- `so.versao_minima` conforme quando a versão é maior ou igual a `22.04` (`22.04.4` passa). Severidade alto.
- `kernel.versao_minima` conforme quando a versão é maior ou igual a `6.5`. O sufixo de pacote, como `-generic`, não entra na conta. Severidade médio.
- `servicos.ativos` conforme quando `ssh`, `containerd`, `node_exporter` e `chrony` estão ativos. Nome do baseline sem sufixo corresponde à unidade `.service`. Severidade alto.
- `servicos.proibidos` conforme quando `telnet.socket` e `rpcbind.socket` não estão entre as unidades ativas. Nome que já traz sufixo corresponde por igualdade. Severidade alto.
- Unidade ativa que não está nessas listas não gera desvio.
- `swap.habilitado` conforme quando o swap está desligado. Se estiver ligado, o encontrado inclui o tamanho, no feitio `true (4G)`. Severidade crítico.
- `portas_em_escuta.publicas_permitidas` conforme quando toda porta com bind público está em `[22]`. Bind público é `0.0.0.0`, `::` e IP que não seja loopback nem endereço privado. Severidade crítico.
- `portas_em_escuta.somente_rede_interna` conforme quando a porta `9100`, se estiver em escuta, não tem bind público. `9100` só em loopback permanece conforme: loopback não é publicação. `9100` ausente não viola esta regra. A porta desta lista não gera um segundo desvio em `publicas_permitidas`. Severidade crítico.
- `chaves_ssh.emitidas_por` conforme quando há ao menos uma chave autorizada e todas as identificações apontam para `metacortex-platform` (a identificação contém esse emissor, como `platform@metacortex-platform`). Severidade crítico.
- `ssh.login_de_root` conforme somente quando a configuração efetiva é `no`. `yes`, `prohibit-password` e `forced-commands-only` são desvio. Severidade alto.
- `ntp.sincronizado` conforme quando o relógio está sincronizado. O mecanismo fica no inventário. Quem exige `chrony` ativo é `servicos.ativos`: relógio sincronizado só por `systemd-timesyncd` passa nesta regra e desvia em `servicos.ativos` se o `chrony` não estiver ativo. Severidade médio.
- A quantidade de chaves no laudo de máquina é o número de identificações listadas, como no template JSON. Não há campo numérico separado.
- O laudo de máquina segue [template.json](../templates/template.json): `host`, `inventario`, `conformidade` e `resumo`. O array `conformidade` traz `desvio` (com `severidade`: `critico`, `alto`, `medio`) e `nao_verificado` (com `motivo`, encontrado nulo, sem severidade). Os nomes das regras conformes ficam na seção Conforme do Markdown e na contagem `resumo.conforme`. `por_severidade` conta só desvio.
- O laudo humano segue [template.md](../templates/template.md): título com hostname e endereço, linha com instante em minuto e `baseline v{versao}`, seção Desvios da severidade mais alta para a mais baixa (`crítico`, `alto`, `médio`), seção Não verificado (regra e motivo) e seção Conforme com os nomes separados por ` · `. A versão do baseline aparece nessa linha e não no JSON.
- Os arquivos saem no diretório de trabalho: `{hostname}.json` e `{hostname}.md`. Sem hostname, o endereço entra no nome.
- `resumo.desvio`, `resumo.nao_verificado` e `resumo.conforme` fecham com as seções. Host conforme sai com nenhum desvio.
- Regra `nao_verificado` não entra na seção Conforme nem em `resumo.conforme`.
- O conteúdo da chave não aparece na saída, na saída de erro nem em log. O caminho do arquivo de chave também fica de fora das mensagens.
- Com o host no mesmo estado, a segunda execução repete vereditos, inventário, ordem e código de saída. Muda o instante da coleta.

**Edge cases:**

- Fato que a sessão não consegue ler → essa regra sai `nao_verificado`, com motivo, e as outras continuam julgadas.
- `ssh.login_de_root` sem permissão para a configuração efetiva → `nao_verificado`, encontrado nulo, motivo no feitio do template ("exige privilégio que o usuário da coleta não tem").
- `chrony` ausente na lista de unidades ativas → desvio em `servicos.ativos`, esperado no feitio `chrony ativo`, encontrado `ausente`.
- `9100` em `0.0.0.0` → desvio crítico em `somente_rede_interna` (`9100 na rede interna` / `9100 em 0.0.0.0`), sem segundo desvio em `publicas_permitidas`.
- Nenhuma chave autorizada, ou chave sem identificação, ou identificação de outro emissor → desvio crítico em `chaves_ssh.emitidas_por`.
- Chave autorizada em arquivo que a sessão não lê → essa chave não entra no inventário; se por isso a regra não puder ser julgada, sai `nao_verificado`.
- Lista de portas lida com sucesso e vazia → não há escuta; não é `nao_verificado`.
- Leitura de portas, serviços ou chaves que falha → a regra que dependia dessa leitura sai `nao_verificado`; o restante segue.
- Segunda execução com o host estável → os dois arquivos diferem só no instante.

### US02: Usar o resultado num pipeline

Como operador do parque, quero que a execução termine com um código que a esteira entenda, para barrar VM fora do padrão sem ler o laudo e sem tratar falha de conexão como máquina conforme.

**Rules:**

- Código 0: as onze regras `conforme`. Laudo gravado. `resumo.desvio` é 0 e a seção Desvios não lista regra.
- Código 1: um ou mais `desvio`. Laudo gravado. Vale também quando outra regra ficou `nao_verificado`.
- Código 2: nenhum `desvio` e um ou mais `nao_verificado`. Laudo gravado.
- Código 3: a execução não auditou (conexão, baseline, argumento ou espera que não completa). Não grava laudo novo.
- Desvio ganha de não verificado na hora de escolher o código: o host já está fora do padrão e o laudo ainda lista o que faltou ler.
- Endereço errado, chave recusada ou SSH fora do ar produzem código 3, mensagem dizendo qual foi o caso, sem stack trace e sem a chave. O código é diferente de 0.
- Não há arquivo de log. Erro vai para a saída de erro, com o mesmo filtro da chave.
- Falha operacional não apaga um laudo já gravado no diretório.
- A espera da conexão tem fim; tempo esgotado é o mesmo desfecho de host inalcançável (código 3, sem laudo novo).

**Edge cases:**

- Host conforme → código 0, seção Desvios vazia, nenhum item de desvio no JSON.
- Host com desvio e com regra não verificada ao mesmo tempo → código 1; o JSON traz os dois vereditos, e o Markdown separa Desvios de Não verificado.
- Só regras não verificadas, sem desvio → código 2; essas regras não aparecem como conforme.
- Baseline ausente ou ilegível → código 3, sem laudo, mensagem dizendo que o baseline não pôde ser lido, sem stack trace.
- Argumento obrigatório ausente (endereço, usuário ou chave) → código 3, sem laudo, mensagem dizendo o que faltou, sem stack trace.

## 4. Fluxo de Negócio

```
Operador indica endereço, usuário e chave
        │
        ▼
Consegue auditar a VM?
        ├── não (endereço errado, chave recusada, SSH fora do ar,
        │        baseline ou argumento inválido, espera esgotada)
        │         └── código 3
        │              mensagem do caso, sem stack trace e sem a chave
        │              não grava laudo novo
        └── sim
              │
              ▼
        Cada regra do baseline
              ├── não deu para ler ──▶ nao_verificado (com motivo)
              ├── leu e bate ────────▶ conforme
              └── leu e não bate ────▶ desvio + severidade do baseline
              │
              ▼
        Há algum desvio?
              ├── sim ──▶ código 1 + os dois laudos
              └── não
                    │
                    ▼
              Há nao_verificado?
                    ├── sim ──▶ código 2 + os dois laudos
                    └── não ──▶ código 0 + os dois laudos
                                (nenhum desvio)
```

## 5. Critérios de Aceite

### 5a. Critérios de aceite da feature

| Critério | Razão de negócio | Como verificar (observável) |
|----------|------------------|-----------------------------|
| Host com as onze regras conformes sai sem nenhum desvio, código 0, `resumo.desvio` 0 e seção Desvios sem regra | Host no padrão não pode parecer incidente | VM ou fixture que cumpre o baseline; ler os dois laudos e o código |
| Cada desvio sai com a severidade do baseline (`crítico`/`alto`/`médio` no Markdown; `critico`/`alto`/`medio` no JSON) | O operador prioriza o que é crítico sem reabrir o baseline | VM ou fixture com swap ligado, `9100` em `0.0.0.0`, `chrony` ausente e kernel abaixo de `6.5`; conferir as quatro severidades |
| Regra que não pôde ser verificada sai `nao_verificado`, com motivo, na seção Não verificado e no array `conformidade`, fora da seção Conforme e de `resumo.conforme` | Lacuna de leitura não pode ser aprovada em silêncio | Sessão sem permissão para a configuração efetiva do SSH; a regra de login de root fica `nao_verificado` e as outras seguem julgadas |
| Os dois laudos seguem os templates e o `resumo` fecha com as seções | Pessoa e pipeline precisam ler o mesmo resultado | Comparar a forma de `{hostname}.json` e `{hostname}.md` com os templates; somar conforme + desvio + não verificado = 11 |
| Endereço errado, chave recusada ou SSH fora do ar: código 3, sem laudo novo, mensagem que diz qual foi o caso, sem stack trace e sem a chave | Falha de alcance não pode parecer host conforme nem vazar credencial | Provocar cada uma das três causas; o código é diferente de 0; a saída de erro não contém stack trace nem a chave |
| Segunda execução, host no mesmo estado, devolve o mesmo resultado; muda só o instante da coleta | Laudo que muda sozinho não serve para substituir o Roster | Rodar duas vezes contra o mesmo host estável e diffir os arquivos |
| Conteúdo da chave ausente da saída, da saída de erro e de log | A chave é credencial | Rodar com falha de autenticação e com sucesso; procurar o material da chave na saída |
| Nada é instalado, escrito ou corrigido no host auditado | A auditoria não pode ser mais uma fonte de drift | Conferir o host antes e depois de uma execução (pacotes, arquivos, serviços, chaves) |

### 5b. Métricas de sucesso

| Métrica | Baseline (fonte) | Meta | Prazo | Mín. aceitável | Responsável |
|---------|-------------------|------|-------|-----------------|-------------|
| VM apontada recebe laudo cujo veredito se repete | A levantar — hoje não há laudo automático; o Roster é manual | 100% das execuções repetidas, no mesmo estado, diferem só no instante | Na entrega desta feature | Qualquer diferença além do instante reprova a entrega | Operador do parque |
| Host inalcançável tratado como conforme | A levantar — não há medição; o risco é o código 0 ou um laudo vazio | 0 ocorrências | Na entrega desta feature | Uma ocorrência reprova a entrega | Operador do parque |

## 6. Milestones

### Milestone 1: Laudo de uma VM utilizável por pessoa e por pipeline

**Por que é um marco:** Quem opera aponta uma VM e passa a dizer se ela está no padrão, o que desvia e o que não deu para ver. A esteira usa o mesmo resultado, e um host que não foi alcançado não se confunde com um host conforme. Antes disso o Roster continua sendo a única palavra, e ela está desatualizada.

**Funcionalidades:** US01, US02

**Checklist de aceite** (marcado pelo Aprovador após a implementação):

- [ ] Host conforme sai sem nenhum desvio, código 0
- [ ] Cada desvio classificado pela severidade do baseline, nos dois laudos
- [ ] `nao_verificado` separado de conforme, com motivo, e as outras regras julgadas
- [ ] Os dois arquivos seguem os templates e o resumo fecha com onze regras
- [ ] Endereço errado, chave recusada e SSH fora do ar: código 3, mensagem do caso, sem stack trace, sem chave, sem laudo novo
- [ ] Segunda execução devolve o mesmo resultado; muda só o instante
- [ ] Chave ausente da saída, da saída de erro e de log
- [ ] Host auditado sem instalação, escrita ou correção feitas pela ferramenta

**Aprovador:** Operador do parque

## 7. Riscos e Dependências

| Risco | Impacto | Mitigação | Status |
|-------|---------|-----------|--------|
| A sessão comum não lê a configuração efetiva do SSH, e `ssh.login_de_root` fica sempre `nao_verificado`. O código 0 não aparece em VM real | Médio | Código 2 torna a lacuna visível e separada de conforme. O baseline continua exigindo a regra | Monitorando |
| O baseline v1 não descreve o parque que o operador tem na cabeça, e um laudo "conforme" gera desconfiança | Alto | A versão do baseline vai no laudo humano. Mudança de padrão é mudança do arquivo, não da ferramenta | Monitorando |
| Mensagem de falha de SSH repete caminho ou conteúdo da chave | Alto | Erro de credencial sai filtrado, sem stack trace | Pendente |
| `9100` só em loopback conta como conforme e o exportador não é alcançável na rede interna | Médio | A regra proíbe bind público; alcance do exportador fica com `servicos.ativos` e com o bind interno quando existir | Monitorando |

**Dependências:**

| Dependência | Tipo | Status | Impacto se bloqueado |
|-------------|------|--------|----------------------|
| Acesso SSH, a partir da máquina de quem opera, à VM a auditar | Externa | A confirmar na primeira execução real | O Milestone 1 não se prova em host de verdade; fixture cobre o veredito, não a sessão |
| Baseline v1 e os dois templates no repositório | Interna | Disponível | Sem eles o laudo não tem padrão nem forma |

Nenhum outro PRD deste ticket descreve comportamento que esta feature pressuponha. `depends_on` fica vazio.

## 8. Referências

- [Baseline do parque](../regras/baseline.yml) — regras, valores esperados e severidade (versão 1)
- [Template do laudo JSON](../templates/template.json) — forma do laudo para pipeline
- [Template do laudo Markdown](../templates/template.md) — forma do laudo para leitura humana
- [ADR 001: CLI em Python 3 e OpenSSH somente leitura](../adrs/001-python-openssh-somente-leitura.md) — linguagem, canal com o host e falha de coleta

## 9. Registro de Decisões

- **2026-12-15:** Uma execução audita uma VM, na máquina de quem opera, por SSH, com endereço, usuário e chave privada. Motivo: as VMs não têm agente e esta peça não instala nenhum; o Roster deixa de ser a fonte do estado.
- **2026-12-15:** O padrão comparado é `docs/regras/baseline.yml`. Motivo: o arquivo do ticket passou a ter esse nome; a versão entra na linha do laudo humano.
- **2026-12-15:** Três vereditos, severidade só no desvio, `nao_verificado` fora de conforme. Motivo: lacuna de privilégio não pode parecer aprovação nem desvio.
- **2026-12-15:** Login de root usa a configuração efetiva, e só `no` é conforme. A ferramenta não eleva privilégio. Motivo: o valor escrito no arquivo pode não ser o que o SSH aplica; sem permissão, a regra fica `nao_verificado`.
- **2026-12-15:** `9100` em `0.0.0.0` desvia só em `somente_rede_interna`. Loopback não conta como publicação. `9100` ausente não viola essa regra. Motivo: bind público e bind interno têm vereditos diferentes, e a falta do serviço já é outra regra.
- **2026-12-15:** Chave sem o emissor `metacortex-platform`, ou nenhuma chave, é desvio crítico. Motivo: chave que ficou para trás é o problema do Roster; quantidade sem identificação não basta.
- **2026-12-15:** Dois laudos por execução concluída, nos templates. Nomes conformes só no Markdown e em `resumo.conforme`. Versão do baseline só no Markdown. Arquivos `{hostname}.json` e `{hostname}.md` no diretório de trabalho. Motivo: seguir os templates sem misturar os dois na mesma saída.
- **2026-12-15:** Códigos 0, 1, 2 e 3, com desvio ganhando de não verificado. Motivo: um pipeline precisa separar "no padrão", "fora do padrão", "laudo incompleto" e "não auditou".
- **2026-12-15:** `depends_on` vazio. Motivo: não há PRD anterior neste ticket cujo comportamento esta feature pressuponha.
- **2026-12-15:** Premissas confirmadas: prioridade alta; porta 22 e conexão direta, sem salto; coleta de unidades só `service` e `socket`; caminho da chave fora das mensagens; chave ilegível que impede o julgamento sai `nao_verificado`; sem arquivo de log; falha operacional não apaga laudo anterior; espera esgotada, baseline ilegível e argumento ausente são código 3, com mensagem do caso e sem stack trace. Motivo: confirmação do operador sobre o rascunho.
- **2026-12-15:** Linguagem, canal SSH e falha de coleta ficam no ADR 001, fora deste PRD. Motivo: são realização técnica; o PRD continua só com o comportamento do laudo.

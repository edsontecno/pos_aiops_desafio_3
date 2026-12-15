## Context

Não existe CLI de auditoria neste repositório. O baseline e os dois templates já estão em `docs/`. O comportamento exigido está em `specs/auditoria-vm/spec.md`. A motivação está em `proposal.md`.

O ticket 01 já executa Python 3 com PyYAML (`check_manifests.py`). A máquina de quem opera é quem abre o SSH; a VM não recebe agente.

## Goals / Non-Goals

**Goals:**

- Uma execução abre uma sessão SSH somente leitura, julga as onze regras e grava os dois laudos.
- Falha de sessão e falha de uma leitura têm desfechos diferentes (código 3 versus `nao_verificado`).
- Conteúdo e caminho da chave não aparecem em relatório nem em erro.
- Segunda execução, com o host estável, difere só no instante da coleta.

**Non-Goals:**

- Varredura do parque, atualização do Roster, correção do host, histórico entre laudos.
- Elevar privilégio para fechar `ssh.login_de_root`.
- Embutir uma implementação de SSH no processo Python.

## Decisions

### Python 3 e PyYAML

O CLI é Python 3, biblioteca padrão para argumentos, JSON, Markdown e o processo `ssh`. O baseline YAML usa PyYAML, a mesma dependência do ticket 01.

Alternativa Bash: o parsing das onze regras e o vazamento da chave em trace de shell pesam contra. Alternativa Go com SSH embutido: toolchain novo para um processo curto. Alternativa Paramiko: duplica a política de chave de host que o OpenSSH do operador já tem.

### Uma sessão OpenSSH, isolada da config pessoal

Cada execução chama o executável `ssh` do `PATH` uma vez. A sessão recebe só endereço, usuário, arquivo de chave e porta 22. A config `~/.ssh/config` não entra, para um `ProxyJump` ou outra identidade não mudarem o alvo. Sem TTY, sem encaminhamento, sem agente SSH, sem modo verboso. A chave vai como argumento de arquivo, sem shell intermediário.

No remoto só há comandos de leitura. Não há `sudo`. Login de root pede a configuração que o `sshd` aplica; ler `sshd_config` não atende a spec.

A espera é 10 segundos para abrir a sessão e 15 segundos para cada leitura. Acima disso o caso é falha de alcance ou leitura falha, não lentidão a tolerar. A primeira conexão grava a chave do host em `known_hosts` próprio da ferramenta (`~/.cache/auditoria-vm/known_hosts`, ou `$XDG_CACHE_HOME` quando existir), fora do `known_hosts` pessoal. Chave de host diferente na execução seguinte impede a sessão.

### Falha de coleta por leitura

A sessão que não abre (endereço, chave recusada, SSH parado, arquivo de chave ilegível, baseline ilegível, argumento ausente, 10 segundos esgotados) termina em código 3, uma linha nomeando o caso, sem laudo novo e sem apagar laudo anterior.

Com a sessão aberta, cada leitura é isolada. Sucesso com lista vazia é fato e entra no veredito. Falha (permissão, comando ausente, 15 segundos, saída ilegível) esvazia só o fato daquela leitura; as regras que dependem dele ficam `nao_verificado` com motivo de uma frase, sem traceback e sem stderr cru. As outras leituras seguem. Hostname vazio não derruba o laudo: o endereço entra no nome dos arquivos.

| Leitura | Regras afetadas se falhar |
|---|---|
| Sistema operacional | `so.distribuicao`, `so.versao_minima` |
| Kernel | `kernel.versao_minima` |
| Unidades ativas | `servicos.ativos`, `servicos.proibidos` |
| Swap | `swap.habilitado` |
| Portas | as duas regras de `portas_em_escuta` |
| Chaves autorizadas | `chaves_ssh.emitidas_por` |
| Configuração efetiva do SSH | `ssh.login_de_root` |
| Tempo | `ntp.sincronizado` |

### Julgamento e emissão separados da coleta

A coleta devolve fatos ou vazio. O julgamento aplica as onze regras da spec e a severidade do baseline, sem novo acesso ao host. A emissão escreve `{hostname}.json` e `{hostname}.md` no diretório de trabalho, na ordem estável (para o diff da segunda execução mostrar só o instante). O código de saída é 0, 1 ou 2 a partir dos vereditos, com desvio ganhando de `nao_verificado`. Erro vai para a saída de erro, filtrado; não há arquivo de log.

### Três estágios no processo

Um comando de CLI organiza três estágios no mesmo processo: coletar, julgar, emitir. Não há serviço, fila nem estado além do `known_hosts` e dos dois arquivos do laudo.

## Risks / Trade-offs

- [Sem `ssh` no `PATH`] → código 3 com mensagem de cliente ausente. A ferramenta não embute outro cliente.
- [Caminho da chave visível na lista de processos] → as mensagens da ferramenta não o repetem. O `ps` da máquina do operador ainda mostra o argumento do OpenSSH.
- [`known_hosts` próprio] → reinstalação da VM falha a sessão até esse arquivo ser atualizado. Não se mistura com o `known_hosts` pessoal.
- [Login de root sem privilégio] → a regra fica `nao_verificado` e o código 0 não aparece em VM real. A spec já trata isso como laudo incompleto (código 2), não como conforme.
- [Limites de 10s e 15s] → rede mais lenta que o exemplo `10.42.7.14` pode marcar coleta válida como falha. Os limites ficam neste desenho, não na spec, para poderem ser ajustados sem mudar o veredito.

## Migration Plan

Não há ferramenta anterior para migrar. O Roster continua manual. Adotar é passar a invocar o CLI; reverter é deixar de invocá-lo. Nenhum dado do host é escrito por esta change.

## Open Questions

Nenhuma. Ajuste futuro dos limites de espera não muda a spec nem a divisão coletar / julgar / emitir.

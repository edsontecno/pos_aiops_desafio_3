---
adr_number: "001"
status: aceita
date: 15/12/2026
prd_refs: ["001"]
references:
  - "../prds/001-auditoria-de-vm.md"
  - "../../ticket-01-padrao-de-manifests/.cursor/skills/metacortex-manifests/scripts/check_manifests.py"
---

# ADR 001: CLI em Python 3, uma sessão OpenSSH somente leitura, falha de coleta por regra

## Contexto

O PRD 001 fixa o laudo de uma VM: a ferramenta roda na máquina de quem opera, recebe endereço, usuário e chave privada, lê o host e compara com o baseline. Não instala agente, não escreve no host e não eleva privilégio. Conexão que não abre é código 3, sem laudo. Dado que a sessão não consegue ler vira `nao_verificado` só na regra que dependia dele.

Faltava decidir três realizações: por qual canal a leitura acontece, o que a ferramenta faz quando um comando de coleta falha, e em que linguagem o CLI é escrito.

O restante do desafio já tem ferramenta determinística em Python 3 (`check_manifests.py`, ticket 01), com `python3` no shebang e PyYAML para ler YAML.

## Decisão

### Linguagem

O CLI é Python 3, no mesmo runtime do `check_manifests.py`.

JSON, argumentos, arquivos e o processo `ssh` saem da biblioteca padrão. O baseline YAML usa PyYAML, a mesma biblioteca que o ticket 01 já importa. Não se fixa versão de pacote além dessa escolha: o projeto ainda não tem manifesto de dependências.

Python cabe porque o programa é um processo curto, o laudo é JSON e Markdown, e o padrão é YAML. Outra linguagem obrigaria um toolchain novo para um único CLI.

### Comunicação com o host

Uma execução abre uma sessão SSH com o cliente OpenSSH da máquina de quem opera. A sessão usa só o que o PRD permite: endereço, usuário, chave privada em arquivo e porta 22.

A configuração SSH do operador não entra. Um `ProxyJump` ou uma identidade gravados em `~/.ssh/config` mudariam o alvo ou a credencial sem o operador ter passado isso nesta execução. A sessão é direta, não interativa, sem TTY, sem encaminhamento e sem agente SSH. A autenticação é só a chave indicada.

A chave chega ao `ssh` como caminho de arquivo, num argumento do processo, sem passar por shell intermediário. O modo verboso do cliente fica desligado. A saída de erro do `ssh` é filtrada antes de chegar ao operador: sem conteúdo da chave, sem caminho da chave e sem stack trace.

No host remoto a sessão só executa leitura. Não há `sudo`, não há escrita e não há instalação. A configuração de login de root é a que o `sshd` está aplicando; ler o arquivo `sshd_config` não cumpre o PRD.

A espera tem limite: 10 segundos para estabelecer a sessão e 15 segundos para cada leitura. O parque de exemplo está em rede privada (`10.42.7.14`); acima disso a execução trata o caso como falha de alcance, não como lentidão a tolerar.

A primeira conexão a um host desconhecido grava a chave do host num `known_hosts` próprio da ferramenta, fora do `known_hosts` pessoal do operador. Conexão seguinte com chave diferente não abre sessão.

### Dado que não pode ser coletado

Há dois desfechos, e eles não se misturam.

```
sessão SSH
    |
    +-- não abre (endereço, chave, SSH parado,
    |             arquivo de chave ilegível, espera de 10s)
    |       código 3
    |       uma linha com o caso
    |       sem laudo novo
    |
    +-- abre
          |
          cada leitura, isolada, até 15s
          |
          +-- leitura ok, inclusive resposta vazia
          |     (nenhuma porta, swap desligado)
          |       a regra é julgada
          |
          +-- leitura falha (permissão, comando ausente,
                tempo, saída ilegível)
                o fato fica vazio
                só as regras que dependiam dele
                saem nao_verificado, com motivo
                a sessão segue para a próxima leitura
```

Uma leitura falha não derruba as outras. O motivo descreve a falta de permissão, o comando ausente ou o tempo esgotado, em uma frase, sem traceback e sem o stderr cru do remoto.

| Leitura que falha | Regras que ficam `nao_verificado` |
|---|---|
| Sistema operacional | `so.distribuicao`, `so.versao_minima` |
| Kernel | `kernel.versao_minima` |
| Unidades ativas | `servicos.ativos`, `servicos.proibidos` |
| Swap | `swap.habilitado` |
| Portas em escuta | `portas_em_escuta.publicas_permitidas`, `portas_em_escuta.somente_rede_interna` |
| Chaves autorizadas | `chaves_ssh.emitidas_por` |
| Configuração efetiva do SSH | `ssh.login_de_root` |
| Sincronização de tempo | `ntp.sincronizado` |

O hostname é identificação, não regra. Se essa leitura falha com a sessão já aberta, o laudo segue com hostname vazio e o endereço entra no nome dos arquivos.

Lista vazia lida com sucesso continua sendo fato: não há porta em escuta, não há unidade ativa, o swap está desligado. Isso é julgado. `nao_verificado` é falha de leitura.

Com a sessão aberta, o laudo é gravado mesmo que toda regra fique `nao_verificado` (código 2, ou código 1 se alguma leitura tiver bastado para um desvio).

## Alternativas consideradas

- **Bash e o cliente `ssh`.** Descartado: o veredito das onze regras e os dois laudos exigem parsing estável; `set -x` e mensagens do shell vazam o caminho da chave com facilidade.
- **Go com biblioteca SSH embutida.** Descartado nesta peça: um binário único não paga um toolchain que o restante do desafio não usa.
- **Python com Paramiko (SSH dentro do processo).** Descartado: a máquina de quem opera já tem OpenSSH, que é o cliente que o parque usa. Embutir outro cliente duplica política de chave de host e de algoritmo. Paramiko voltaria a ser candidato se o OpenSSH do operador não pudesse ser chamado sem a config pessoal.
- **Usar `~/.ssh/config` do operador.** Descartado: o PRD fixa conexão direta na porta 22 com a chave indicada. A config pessoal pode impor salto ou outra identidade.
- **Abortar o laudo inteiro quando uma leitura falha.** Descartado: o PRD separa host inalcançável de regra `nao_verificado`. Um `sshd` sem permissão não pode apagar o veredito do swap.
- **Tratar leitura vazia como `nao_verificado`.** Descartado: porta fechada e swap desligado são estado real do host.

## Consequências

**Positivas:**

- O canal é o SSH que o operador já confia, restrito aos quatro dados da execução.
- Falha de uma leitura preserva o restante do laudo, que é o que permite código 1 e código 2.
- Python 3 e PyYAML reaproveitam o que o ticket 01 já executa.

**Negativas e limitações:**

- O CLI depende do executável `ssh` no `PATH` da máquina de quem opera. Sem ele, a execução termina em código 3.
- A lista de processos dessa máquina mostra o caminho da chave, porque o OpenSSH recebe o arquivo por argumento. As mensagens da ferramenta não repetem esse caminho.
- `known_hosts` próprio grava estado local além dos dois laudos. Chave de host trocada de propósito (reinstalação da VM) passa a falhar a sessão até esse arquivo ser atualizado.
- Login de root segue dependente de privilégio no host. Sem permissão, a regra permanece `nao_verificado` e o código 0 não aparece, como o risco já registrado no PRD.
- Os limites de 10s e 15s são escolha desta decisão. Rede mais lenta que o exemplo `10.42.7.14` pode transformar coleta válida em falha.

## Pendências de validação

- Na primeira VM real, confirmar que a sessão abre sem ler `~/.ssh/config` e sem `sudo`.
- Confirmar que uma permissão negada em `ssh.login_de_root` gera `nao_verificado` e ainda julga as outras regras.
- Confirmar que endereço errado, chave recusada e SSH parado saem em uma linha, código 3, sem stack trace e sem a chave.

## Referências

- [PRD 001: Auditoria de uma VM contra o baseline do parque](../prds/001-auditoria-de-vm.md) — comportamento que esta decisão realiza.
- [check_manifests.py](../../ticket-01-padrao-de-manifests/.cursor/skills/metacortex-manifests/scripts/check_manifests.py) — CLI Python 3 já usado no desafio, com PyYAML.

## 1. Projeto

- [x] 1.1 Criar o módulo Python 3 do CLI (entrada de comando e pacote importável) e verificar que `python3 -m` do módulo responde a `--help` sem abrir SSH
- [x] 1.2 Declarar PyYAML como dependência e verificar que um teste importa e lê `docs/regras/baseline.yml` com `versao: 1` e as onze regras

## 2. Julgamento

- [x] 2.1 Implementar o julgamento das onze regras a partir de fatos já coletados (sem SSH) e verificar, com testes, os cenários da spec: Ubuntu 22.04.4 conforme, kernel `5.15.0-118-generic` desvio médio, chrony ausente, socket proibido, swap `4G` crítico, `9100` em `0.0.0.0` só na regra interna, `9100` em loopback conforme, chave de outro emissor, zero chaves, `prohibit-password` desvio, timesyncd sem chrony
- [x] 2.2 Implementar `nao_verificado` quando o fato vem vazio por falha de leitura, e verificar que a regra não entra em conforme, que as outras regras seguem julgadas e que vários itens falhos na mesma regra geram um veredito só
- [x] 2.3 Derivar o código de saída 0, 1 e 2 dos vereditos, com desvio ganhando de `nao_verificado`, e verificar a tabela com testes (onze conformes → 0; desvio mais não verificado → 1; só não verificado → 2)

## 3. Laudos

- [x] 3.1 Emitir o JSON no formato de `docs/templates/template.json` e verificar `host`, `inventario`, `conformidade` (desvio com severidade, não verificado com motivo e encontrado nulo), `resumo` somando 11 e `por_severidade` só com desvios
- [x] 3.2 Emitir o Markdown no formato de `docs/templates/template.md` e verificar título, linha `baseline v1`, Desvios da severidade mais alta à mais baixa, Não verificado, e Conforme separado por ` · `
- [x] 3.3 Gravar `{hostname}.json` e `{hostname}.md` no diretório de trabalho, usando o endereço no nome quando o hostname falta, e verificar que uma segunda emissão com os mesmos fatos difere só no instante da coleta

## 4. Sessão SSH

- [x] 4.1 Abrir uma sessão com o `ssh` do `PATH`, porta 22, usuário, arquivo de chave e endereço, sem config pessoal, sem TTY, sem `sudo` e com espera de 10 segundos, e verificar com um double (ou `ssh` simulado) que `~/.ssh/config` não é lido e que a chave de host vai para `~/.cache/auditoria-vm/known_hosts` (ou `$XDG_CACHE_HOME`)
- [x] 4.2 Executar as leituras somente leitura (sistema, kernel, unidades `service`/`socket`, swap, portas, chaves autorizadas, configuração efetiva do SSH, tempo, hostname), cada uma com limite de 15 segundos, e verificar que o inventário preenche os fatos da spec
- [x] 4.3 Mapear falha de uma leitura às regras da tabela do design, sem encerrar as outras, e verificar que permissão negada em login de root produz `nao_verificado` enquanto o swap ainda é julgado
- [x] 4.4 Filtrar saída de erro (sem conteúdo da chave, sem caminho, sem stack trace, sem arquivo de log) e verificar que chave recusada, endereço errado, SSH parado, chave ilegível, baseline ilegível, argumento ausente e espera esgotada saem em código 3, uma linha nomeando o caso, sem laudo novo e sem apagar laudo já existente

## 5. Execução completa

- [x] 5.1 Ligar coletar, julgar e emitir no mesmo processo e verificar, contra fatos simulados de host conforme, código 0, `resumo.desvio` 0 e seção Desvios vazia
- [x] 5.2 Verificar, no mesmo encadeamento, host com desvios (severidade do baseline nos dois laudos) e host só com regras não verificadas (código 2, fora da seção Conforme)

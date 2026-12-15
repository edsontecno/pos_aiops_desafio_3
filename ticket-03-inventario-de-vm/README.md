# Ticket 03 — Inventário e Auditoria de VM

CLI em Python 3 (`auditoria_vm`) que audita uma VM Linux alcançável por SSH contra o baseline do parque (`docs/regras/baseline.yml`), sem instalar agentes, sem escrever no host auditado e sem elevar privilégios.

A cada execução contra um host, a ferramenta:

1. Abre uma única sessão OpenSSH somente leitura (porta `22`, direta, sem `~/.ssh/config`, sem `sudo`).
2. Coleta os fatos do host (SO, kernel, unidades `service`/`socket`, swap, portas em escuta, chaves SSH autorizadas, configuração efetiva do `sshd` e sincronização NTP).
3. Julga as 11 regras do baseline separando `conforme`, `desvio` (com severidade) e `nao_verificado` (com motivo).
4. Emite dois laudos no diretório de trabalho (`{hostname}.json` e `{hostname}.md`) e encerra com código de saída próprio para pipeline (`0` conforme, `1` desvio, `2` apenas não verificado, `3` falha ao auditar).

```bash
python3 -m auditoria_vm \
  --endereco <IP_OU_HOST> \
  --usuario <USUARIO> \
  --chave <CAMINHO_CHAVE_PRIVADA>
```

---

## 1. Documentos de Spec (PRD, TRD e ADRs)

- **PRD:** [PRD 001 — Auditoria de uma VM contra o baseline do parque](docs/prds/001-auditoria-de-vm.md)
- **ADR:** [ADR 001 — CLI em Python 3, uma sessão OpenSSH somente leitura, falha de coleta por regra](docs/adrs/001-python-openssh-somente-leitura.md)
- **TRD / Desenho Técnico:** consolidado no [ADR 001](docs/adrs/001-python-openssh-somente-leitura.md) e no [Design técnico da change (`design.md`)](openspec/changes/archive/2026-12-15-auditoria-de-vm/design.md)
- **Artefatos de referência:**
  - [Baseline do parque (`baseline.yml` — v1)](docs/regras/baseline.yml)
  - [Template do laudo JSON](docs/templates/template.json)
  - [Template do laudo Markdown](docs/templates/template.md)

---

## 2. Artefatos do Ciclo do OpenSpec

- **Configuração:** [openspec/config.yaml](openspec/config.yaml)
- **Proposta (`proposal.md`):** [openspec/changes/archive/2026-12-15-auditoria-de-vm/proposal.md](openspec/changes/archive/2026-12-15-auditoria-de-vm/proposal.md)
- **Desenho (`design.md`):** [openspec/changes/archive/2026-12-15-auditoria-de-vm/design.md](openspec/changes/archive/2026-12-15-auditoria-de-vm/design.md)
- **Tarefas (`tasks.md`):** [openspec/changes/archive/2026-12-15-auditoria-de-vm/tasks.md](openspec/changes/archive/2026-12-15-auditoria-de-vm/tasks.md)
- **Specs:**
  - Spec delta da change: [openspec/changes/archive/2026-12-15-auditoria-de-vm/specs/auditoria-vm/spec.md](openspec/changes/archive/2026-12-15-auditoria-de-vm/specs/auditoria-vm/spec.md)
  - Spec promovida (vigente após o archive): [openspec/specs/auditoria-vm/spec.md](openspec/specs/auditoria-vm/spec.md)
- **Arquivado ao final:** [openspec/changes/archive/2026-12-15-auditoria-de-vm/](openspec/changes/archive/2026-12-15-auditoria-de-vm/) (metadados em [.openspec.yaml](openspec/changes/archive/2026-12-15-auditoria-de-vm/.openspec.yaml))

---

## 3. Código

- **Pacote principal:** [auditoria_vm/](auditoria_vm/)
  - [auditoria_vm/\_\_main\_\_.py](auditoria_vm/__main__.py) — ponto de entrada (`python3 -m auditoria_vm`)
  - [auditoria_vm/cli.py](auditoria_vm/cli.py) — argumentos, validação, orquestração e códigos de saída
  - [auditoria_vm/coletar.py](auditoria_vm/coletar.py) — sessão OpenSSH isolada, `known_hosts` próprio e filtro de credenciais
  - [auditoria_vm/remoto.sh](auditoria_vm/remoto.sh) — comandos somente leitura executados no host remoto
  - [auditoria_vm/fatos.py](auditoria_vm/fatos.py) — estruturação dos fatos coletados
  - [auditoria_vm/baseline.py](auditoria_vm/baseline.py) — leitura e validação do `baseline.yml`
  - [auditoria_vm/regras.py](auditoria_vm/regras.py) — avaliação das 11 regras do baseline
  - [auditoria_vm/julgar.py](auditoria_vm/julgar.py) — consolidação dos vereditos e cálculo do código de saída
  - [auditoria_vm/emitir.py](auditoria_vm/emitir.py) — geração determinística dos laudos JSON e Markdown
- **Dependências:** [requirements.txt](requirements.txt)
- **Testes automatizados:** [tests/test_auditoria.py](tests/test_auditoria.py)

---

## 4. Evidência de Execução Real contra Host Linux por SSH

Ambiente Linux de validação com OpenSSH containerizado em [docs/executions/Dockerfile](docs/executions/Dockerfile) e [docs/executions/docker-compose.yml](docs/executions/docker-compose.yml) (host `vm-teste-01`, IP `172.21.0.2`, usuário `auditor`).

- **Saída nos dois formatos:**
  - Laudo de máquina (JSON): [docs/executions/vm-teste-01.json](docs/executions/vm-teste-01.json)
  - Laudo humano (Markdown): [docs/executions/vm-teste-01.md](docs/executions/vm-teste-01.md)
- **Código de retorno:**
  - Na execução contra `vm-teste-01`, o resumo resultou em `6` regras `conforme`, `1` `desvio` crítico (`chaves_ssh.emitidas_por` com chave `teste-auditoria@local`) e `4` `nao_verificado` (`servicos.ativos`, `servicos.proibidos`, `ssh.login_de_root`, `ntp.sincronizado`), encerrando com **código `1`** (desvio prevalece sobre `nao_verificado`, conforme [PRD 001 — US02](docs/prds/001-auditoria-de-vm.md)).
- **Comportamento com host inalcançável:**
  - Em caso de endereço inalcançável, SSH parado, chave recusada ou timeout de conexão (`10s`), a execução encerra com **código `3`**, imprime uma única linha em `stderr` nomeando o caso (sem stack trace, sem conteúdo e sem caminho da chave), não grava laudo novo e não apaga laudos anteriores (implementado em [auditoria_vm/cli.py](auditoria_vm/cli.py) e [auditoria_vm/coletar.py](auditoria_vm/coletar.py) e coberto em [tests/test_auditoria.py](tests/test_auditoria.py)).
- **Segunda execução mostrando o mesmo resultado:**
  - Com o host no mesmo estado, a segunda execução preserva os mesmos vereditos, inventário, ordenação e código de saída, alterando apenas o carimbo de tempo (`coletado_em` no JSON e a linha `Coletado em ... UTC` no Markdown), conforme verificado na emissão determinística em [auditoria_vm/emitir.py](auditoria_vm/emitir.py) e [tests/test_auditoria.py](tests/test_auditoria.py).

---

## 5. Curadoria

Principais pontos em que a especificação foi refinada durante o ciclo ou exigiu alinhamento explícito entre o que foi escrito e o que o agente assumiria por padrão:

- **Separação entre comportamento de produto e realização técnica:** decisões de linguagem (Python 3 + PyYAML), canal SSH (`ssh` do `PATH`, sem `~/.ssh/config`, `known_hosts` próprio em `~/.cache/auditoria-vm/known_hosts`) e limites de espera (`10s` sessão / `15s` por leitura) foram retiradas do [PRD 001](docs/prds/001-auditoria-de-vm.md) e isoladas no [ADR 001](docs/adrs/001-python-openssh-somente-leitura.md) e no [design.md](openspec/changes/archive/2026-12-15-auditoria-de-vm/design.md).
- **Caminho do baseline e credenciais fora de mensagens:** o baseline foi fixado em `docs/regras/baseline.yml` (versão exibida apenas no Markdown, não no JSON), e o filtro de erro foi endurecido para omitir não só o conteúdo, mas também o **caminho** do arquivo da chave privada.
- **Leitura vazia vs. falha de leitura (`nao_verificado`):** foi necessário explicitar na spec que lista vazia lida com sucesso (ex.: nenhuma porta em escuta, swap desligado) é fato válido e julgado normalmente, enquanto `nao_verificado` ocorre apenas quando o comando de coleta falha (permissão negada, comando ausente ou saída ilegível — como observado em `vm-teste-01` para `systemctl`, `timedatectl` e `sshd -T`).
- **Regra da porta `9100` e `ssh.login_de_root`:** foi explicitado que `9100` em `0.0.0.0` gera desvio apenas em `portas_em_escuta.somente_rede_interna` (sem duplicar em `publicas_permitidas`), que `9100` em loopback é conforme, e que `ssh.login_de_root` deve consultar a configuração efetiva do `sshd` sem usar `sudo` (ficando `nao_verificado` quando sem privilégio).

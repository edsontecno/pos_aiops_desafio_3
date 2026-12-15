## Why

O Roster do parque é mantido à mão e está desatualizado: hosts mudaram de papel, agentes foram instalados e nunca registrados, chaves SSH ficaram para trás. Ninguém consegue dizer, para uma VM apontada, se ela está no padrão. Esta change entrega a primeira peça do substituto: o laudo de uma VM contra o baseline.

## What Changes

- Nova ferramenta de linha de comando que audita uma VM por execução, na máquina de quem opera, e grava o laudo em JSON e Markdown.
- A execução compara o estado lido no host com `docs/regras/baseline.yml` e classifica cada regra como conforme, desvio ou não verificada, com a severidade do baseline só no desvio.
- O código de saída distingue host no padrão, fora do padrão, laudo incompleto e falha em auditar, para uso em pipeline.
- A sessão é somente leitura: nada é instalado, escrito ou corrigido no host auditado, e nenhum agente é instalado.
- Credencial (conteúdo e caminho da chave privada) fica fora da saída, do log e das mensagens de erro.

## Capabilities

### New Capabilities

- `auditoria-vm`: auditar uma VM por SSH, julgar as regras do baseline e emitir laudo humano, laudo de máquina e código de saída.

### Modified Capabilities

- Nenhuma. Não há specs existentes em `openspec/specs/`.

## Impact

- Novo CLI Python 3 no repositório, dependente do executável `ssh` na máquina de quem opera e de PyYAML para ler o baseline.
- Consome `docs/regras/baseline.yml`, `docs/templates/template.json` e `docs/templates/template.md`.
- Não altera o Roster, não varre o parque e não escreve no host auditado.
- Comportamento de produto está no PRD 001; linguagem, canal SSH e falha de coleta estão no ADR 001.

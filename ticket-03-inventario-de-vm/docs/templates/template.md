# Inventário de construct-node-14 (10.42.7.14)
Coletado em 2026-08-12 09:14 UTC · baseline v1

## Desvios

| Severidade | Regra | Esperado | Encontrado |
|---|---|---|---|
| crítico | swap.habilitado | false | true (4G) |
| crítico | portas_em_escuta.somente_rede_interna | 9100 na rede interna | 9100 em 0.0.0.0 |
| alto | servicos.ativos | chrony ativo | ausente |
| médio | kernel.versao_minima | 6.5 | 5.15.0-118-generic |

## Não verificado

| Regra | Motivo |
|---|---|
| ssh.login_de_root | exige privilégio que o usuário da coleta não tem |

## Conforme
so.distribuicao · so.versao_minima · servicos.proibidos · ntp.sincronizado
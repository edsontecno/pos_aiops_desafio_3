# Origem da skill `metacortex-manifests`

Este documento registra como a skill nasceu, de qual fluxo ela veio, como foi produzida e com quais ferramentas. Serve para quem for manter a skill ou repetir o processo em outro padrão.

**Data:** 2026-12-14
**Local da skill:** `ticket-01-padrao-de-manifests/.cursor/skills/metacortex-manifests/`
**Fonte das regras:** `pattern_metacortex.md` (última revisão do padrão: 2026-07-29)

---

## 1. Resumo

A skill nasceu de uma conversa de brainstorm sobre um pedido: transformar o padrão de manifests da Metacortex em uma skill de projeto, com dois modos (Escrita e Conferência), separação entre script e instrução, e reaproveitamento do Trivy. O brainstorm foi consolidado em dois PRDs (`001` Conferência e `002` Escrita), aprovados pelo usuário. Depois, a skill foi produzida com o auxílio da skill `skill-creator`, com verificação empírica do Trivy antes de escrever o script.

---

## 2. Linha do tempo do fluxo

| Horário (UTC-3) | Etapa | Resultado |
|---|---|---|
| 14:18 | Brainstorm (skill `brainstorm`) | Pedido inicial: skill de projeto com dois modos, curadoria do padrão e uso do Trivy |
| 14:20 | Local definido pelo usuário | `ticket-01-padrao-de-manifests/` |
| 14:37 | Skill `escrever-prd` | Split proposto em dois PRDs; usuário escolheu dois e salvar em `docs/prds/` |
| 14:40 | Revisão das inferências A a D | Decisões fechadas pelo usuário (ver seção 4) |
| 14:40 | Criação dos PRDs | `001-conferencia-manifests.md` e `002-escrita-manifests.md` (status `rascunho`) |
| 14:41 | Aprovação | Usuário disse "pode criar" e "estão aprovados" |
| 14:41 | Mudança de status | Ambos para `pronto`, com ajuste das tabelas de dependências |
| 14:42 | Skill `skill-creator` | Pedido "crie a skill conforme alinhado" |
| 14:42 a 14:46 | Verificação do Trivy, escrita dos arquivos e teste do script | Skill criada |
| 14:48 | Pedido deste documento | Registro da origem |

---

## 3. Ferramentas utilizadas

| Ferramenta | Para quê | Onde apareceu |
|---|---|---|
| Skill `brainstorm` | Modo de maturação: investigar, questionar premissas, consolidar decisões antes de criar | Início da conversa |
| Skill `escrever-prd` | Gerar os PRDs com premissas marcadas inline, seguindo o template da skill | PRDs 001 e 002 |
| Skill `skill-creator` | Orientar o processo de criação da skill (intenção, escrita do SKILL.md, casos de teste) | Último pedido |
| `Read`, `Glob`, `Grep` | Ler o padrão, mapear o workspace e localizar projetos (`kube-news`, `encontros-tech`, `fake-shop`) | Investigação |
| `AskQuestion` | Coletar decisões do usuário em escolhas fechadas (split, local, inferências A a D, escopo) | Brainstorm e PRDs |
| `Write`, `StrReplace` | Criar os PRDs, os arquivos da skill e ajustar status | Produção |
| `Shell` | Verificar versões (`trivy`, `python3`, `pyyaml`), rodar o Trivy e testar o script | Verificação |
| **Trivy 0.77.0** | Descobrir quais regras do padrão o `trivy config` já cobre | Verificação |
| Python 3.10.12 + PyYAML | Implementar `check_manifests.py` | Script |

Não foram usados: Context7 nem busca na web. As informações sobre o Trivy vieram da execução real da ferramenta, não da memória, conforme a regra de volatilidade do brainstorm.

---

## 4. Decisões que definiram a skill

As decisões abaixo foram tomadas pelo usuário, via formulário de escolhas, durante o brainstorm e a escrita dos PRDs.

| Decisão | Escolha | Onde está refletida |
|---|---|---|
| Local da skill | Dentro de `ticket-01-padrao-de-manifests/` | Caminho da skill |
| Projeto do modo Escrita | Genérico: recebe o projeto como entrada | `SKILL.md`, modo 2 |
| Escopo da Conferência | Diretório inteiro | `check_manifests.py` (`check_all`) |
| A. `app.kubernetes.io/instance` | Igual ao namespace | Regra 1.3 no script e no catálogo |
| B. Nome do container | Igual a `app.kubernetes.io/name` | Regra 1.6 no script e no catálogo |
| C. `runAsUser` | Exatamente `10001` | Regra 3.2 no script e no catálogo |
| D. PDB em `prod` | Obrigatório (bloqueio), contrariando o título "recomendado" do padrão | Regra 2.5 no script e no catálogo |

Outras decisões de curadoria (o que ficou de fora) estão justificadas na seção 7 de `references/regras-metacortex.md`.

---

## 5. Como a skill foi produzida

### 5.1 Investigação (brainstorm)

1. Li o `pattern_metacortex.md` inteiro.
2. Mapeei o workspace. Não havia manifests nem `docs/`.
3. Li projetos candidatos para o modo Escrita. Encontrei `kube-news` com `/health` e `/ready`, e `encontros-tech` e `fake-shop` sem endpoints de saúde. O app do exemplo do padrão (`nyx-api`) não existe no repositório. O usuário decidiu que a skill seria genérica.
4. Identifiquei um risco no README do `kube-news`: contém uma senha padrão de banco. Isso virou regra explícita de não copiar credenciais de projeto para os manifests.

### 5.2 Curadoria

Classifiquei cada regra em três destinos: **Trivy**, **script** ou **instrução**. Itens de vocabulário, o exemplo `nyx-api`, o histórico e a regra de bolso de memória ficaram fora. A tabela completa está em `references/regras-metacortex.md`.

### 5.3 PRDs

Usei a skill `escrever-prd`. Ela exige um split proposto antes de gerar, então perguntei ao usuário e ele escolheu dois PRDs. Cada premissa foi marcada inline com `*(premissa — confirme ou corrija)*` para revisão. O PRD 002 depende do 001 via `depends_on`.

### 5.4 Verificação do Trivy (antes de escrever o script)

Conforme pedido, rodei o Trivy antes de escrever qualquer script. Fiz isso com um manifest de fixture contendo violações do padrão (namespace inválido, `hostNetwork`, `privileged`, `:latest`, segredo em `env`, seletor errado, `runAsUser: 0` e outras) e executei:

```bash
trivy config --format json --quiet <dir>
```

Achados observados, na versão 0.77.0:

| ID | Severidade | Título do Trivy | Regra do padrão que cobre |
|---|---|---|---|
| KSV-0001 | MEDIUM | Can elevate its own privileges | 3.2 |
| KSV-0003 | LOW | some containers do not drop all capabilities | 3.2 |
| KSV-0004 | LOW | some containers do not drop any capabilities | 3.2 |
| KSV-0009 | HIGH | Access to host network | 3.6 |
| KSV-0010 | HIGH | Access to host PID | 3.6 |
| KSV-0011 | LOW | CPU not limited | 2.1 |
| KSV-0012 | MEDIUM | Runs as root user | 3.2 |
| KSV-0013 | MEDIUM | Image tag ":latest" used | 3.1 |
| KSV-0014 | HIGH | Root file system is not read-only | 3.2 |
| KSV-0015 | LOW | CPU requests not specified | 2.1 |
| KSV-0016 | LOW | Memory requests not specified | 2.1 |
| KSV-0017 | HIGH | Privileged | 3.6 |
| KSV-0018 | LOW | Memory not limited | 2.1 |
| KSV-0020 | LOW | Runs with UID <= 10000 | 3.2 (consolidado com a regra do script) |
| KSV-0021 | LOW | Runs with GID <= 10000 | Não está no padrão |
| KSV-0030 | LOW | Seccomp profile not set | Não está no padrão |
| KSV-0104 | MEDIUM | Seccomp policies disabled | Não está no padrão |
| KSV-0105 | LOW | Containers must not set runAsUser to 0 | 3.2 |
| KSV-0106 | LOW | Container capabilities must only include NET_BIND_SERVICE | Conflita com `drop: ["ALL"]` do padrão; não aplicar |
| KSV-0118 | HIGH | Default security context configured | Redundante com a regra 3.2 |

Pontos que o Trivy **não** cobre, confirmados pelo mesmo teste: rótulos obrigatórios, namespace no formato `<cliente>-<ambiente>`, seletor cruzado entre objetos, `automountServiceAccountToken`, ServiceAccount dedicada, segredo em `env`, `registry.metacortex.io`, PDB e réplicas por ambiente. Esses são responsabilidade do script e das instruções.

**Limite dessa verificação:** o teste confirma os IDs que o Trivy emitiu para aquela fixture. Não é um inventário completo do catálogo. A cobertura real deve ser reconfirmada quando a versão do Trivy mudar.

Observação técnica: a primeira tentativa com `--format json` sem `--quiet` misturou logs no stdout e quebrou o parse. A segunda, com `--quiet`, funcionou. A primeira execução também baixou o bundle de checks da internet.

### 5.5 Escrita da skill

Com o `skill-creator` como guia, escrevi três arquivos:

- `SKILL.md`: frontmatter com `name` e `description` (com gatilhos explícitos, no estilo "pushy" que o skill-creator recomenda), dois modos e a separação entre Trivy, script e instrução.
- `references/regras-metacortex.md`: catálogo com matriz de cobertura, decisões A a D e curadoria. Separado do `SKILL.md` porque é longo, e o skill-creator recomenda essa divisão para material de referência.
- `scripts/check_manifests.py`: validador com `pyyaml`. Recebe um diretório, varre todos os YAML, faz checagens por objeto e cross-object, e retorna código `1` em reprovação.

### 5.6 Teste feito

Rodei o script sobre uma fixture **conforme** ao padrão (Deployment, Service, PDB, ServiceAccount em `nyx-prod`). Resultado: `APROVADO`, código de saída `0`.

---

## 6. Interpretações que tomei sem perguntar

Estas decisões estão no código, mas não foram submetidas ao usuário. Devem ser revisadas:

1. **`maxSurge: 1` obrigatório em `prod`.** O padrão exige `maxUnavailable: 0` no texto e mostra `maxSurge: 1` no exemplo. Tratei o exemplo como exigência.
2. **`replicas` ausente conta como 1.** Em `prod`, isso gera bloqueio.
3. **`runAsUser` com fallback para o `securityContext` do pod.** Se o container não declara, uso o valor do pod.
4. **`automountServiceAccountToken` verificado só no `spec.template.spec`.** O padrão também admite declaração na ServiceAccount, que o script não considera.
5. **Heurística de segredo por nome de chave.** Casam padrões como `password`, `secret`, `token`, `database_url`, `api_key` e URLs com credenciais. Há risco de falso positivo, por exemplo `TOKEN_TTL`.
6. **ServiceAccount dedicada é recomendada, não obrigatória.** Segui a classificação do título da regra 3.5.
7. **Escrita de Service com `port: 80`.** Veio do exemplo do padrão, não do projeto.

---

## 7. O que o skill-creator pede e que não foi feito

O skill-creator recomenda um ciclo de avaliação antes de dar a skill por pronta. **Esse ciclo não foi executado:**

- Não criei `evals/evals.json` com casos de teste reais.
- Não rodei a skill com e sem skill (baseline) em subagentes.
- Não gerei o benchmark nem abri o visualizador de revisão.
- Não otimizei a `description` com o script de triggering.
- Não empacotei a skill em `.skill`.

O que existe é um teste unitário do script em uma fixture conforme, e a verificação do Trivy. O comportamento da skill como um todo, incluindo o modo Escrita e a leitura de projeto, **não foi testado**.

---

## 8. Limitações conhecidas

- O script não foi testado contra fixture **não conforme**. Só o caso conforme foi executado.
- O modo Escrita depende de julgamento do agente para ler o projeto. Não há script para isso.
- As regras de instrução (`2.2`, `2.6`, `3.2` com `emptyDir`, `3.4` com uso de API) não são verificáveis automaticamente.
- A matriz de cobertura do Trivy é válida para a versão 0.77.0 e para a fixture usada.
- O PRD 001 ainda diz que a cobertura do Trivy está "a verificar" na seção de dependências. Esta verificação já foi feita, então a tabela deve ser atualizada.

---

## 9. Próximos passos sugeridos

1. Criar fixtures não conformes (uma por regra) e confirmar que o script detecta cada violação.
2. Rodar o modo Conferência sobre um diretório com violações reais e comparar com o resultado de `trivy config`.
3. Rodar o modo Escrita sobre `kube-news` e revisar o resultado com o padrão.
4. Seguir o ciclo do skill-creator: escrever `evals/evals.json`, rodar com e sem skill, revisar, e só então otimizar a `description`.
5. Atualizar a seção de dependências do PRD 001 com a cobertura confirmada do Trivy.

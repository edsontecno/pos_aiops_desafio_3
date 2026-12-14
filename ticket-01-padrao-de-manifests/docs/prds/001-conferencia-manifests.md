---
prd_number: "001"
status: pronto
priority: alta # premissa — confirme ou corrija
created: 2026-12-14
depends_on: []
references:
  - "[Padrão de Manifests da Metacortex](/home/edson/Documentos/AIOPS/repos/desafio_3/pattern_metacortex.md)"
---

# PRD 001: Conferência de manifests contra o padrão Metacortex

## 1. Contexto

- **Produto/área:** Plataforma de clusters da Metacortex. Todo manifest que sobe para qualquer cluster do parque passa por revisão de Plataforma e Segurança & Compliance.
- **Estado atual:** o padrão vive em uma página de wiki e a revisão é manual. O Trivy roda sobre o diretório de manifests, mas não conhece as regras de convenção (nomes, rótulos, seletores, réplicas por ambiente). Erros de seletor são silenciosos: o objeto sobe, a revisão passa e o Service fica sem endpoint.
- **Problema:** a revisão gasta atenção com o que é mecânico, e as violações só são barradas se o revisor lembrar de cada regra. Se não resolvermos, manifest fora do padrão entra em cluster e a barreira depende de um revisor atento.

> Ponteiro técnico: forma de execução e catálogo de regras técnicas ficam no TRD da skill, fora deste PRD.

## 2. Solução Proposta

### Visão de produto

- Um revisor aponta um diretório de manifests e recebe, de uma vez, a lista de violações do padrão, com a regra, a classificação e o objeto afetado.
- Regras que se resolvem sem o código do projeto são barradas automaticamente. Regras que só o código esclarece aparecem como "a confirmar", nunca como aprovadas em silêncio.
- A conferência complementa o Trivy: não repete o que ele já verifica.
- O mesmo resultado serve à revisão humana e à esteira, que aprova ou reprova.

### Decisões de produto

1. A conferência opera sobre um diretório inteiro. Seletores, PDB e ServiceAccount só se verificam cruzando objetos, e é esse cruzamento que pega o erro silencioso.
2. Obrigatório e proibido reprovam. Recomendado gera aviso, e a exceção precisa de justificativa no PR, como o padrão já determina.
3. Regra proibida não tem exceção e não pode ser silenciada por configuração do projeto. *(premissa — confirme ou corrija: vale também para supressão pela ferramenta de varredura)*
4. Regra que depende do código do projeto, quando o código não foi informado, vira "a confirmar" e nunca é aprovada automaticamente. *(premissa — confirme ou corrija)*

### Fora do escopo

- **Limite de memória entre 1,5x e 2x do consumo observado:** exige métrica de consumo, que não existe no manifest.
- **Reimplementar regras que o Trivy já cobre:** a conferência consome o resultado da varredura, não a substitui. *(premissa — confirme ou corrija; depende da verificação de cobertura do Trivy, ainda não feita)*
- **Aprovação e validade de exceções:** é processo de PR com Segurança & Compliance. A conferência não verifica se existe aprovação.
- **Correção automática de arquivos:** a conferência só aponta. *(premissa — confirme ou corrija)*
- **Escrita de manifests novos:** é o PRD 002.
- **Consistência entre `port` e `targetPort` do Service:** não está no padrão.
- **Bloco de vocabulário do padrão:** é material didático, não regra.

## 3. Funcionalidades

### US01: Conferir um diretório de manifests contra o padrão

Como revisor de Plataforma, quero apontar um diretório de manifests e ver todas as violações do padrão de uma vez, para revisar o que importa e não o que é mecânico.

**Rules:**

- A conferência analisa todos os objetos do diretório e cruza os que se relacionam: seletor de Service com os pods do Deployment, PDB e ServiceAccount com os workloads.
- Cada violação traz: identificador da regra, classificação (obrigatório, recomendado ou proibido), tipo e nome do objeto e arquivo de origem.
- O ambiente de cada objeto vem do sufixo do namespace (`dev`, `stg` ou `prod`).
- Imagem sem tag ou com `:latest` é violação, pois a tag implícita é `latest`. *(premissa — confirme ou corrija)*
- Rótulo `app:` sozinho não atende à regra de rótulos obrigatórios.
- O padrão exige PDB em produção com mais de uma réplica, mesmo que o título da seção diga recomendado. *(decisão do usuário, registrada na seção 9)*

**Edge cases:**

- Diretório sem manifests → a conferência informa que não há nada a conferir e nunca responde "aprovado". *(premissa — confirme ou corrija)*
- Arquivo com YAML inválido → aponta o arquivo; os demais arquivos continuam sendo conferidos.
- Objeto sem namespace, ou com namespace fora do formato `<cliente>-<ambiente>` → violação de namespace; as regras que dependem do ambiente ficam "a confirmar". *(premissa — confirme ou corrija)*
- Seletor de Service que não casa com nenhum pod do diretório → violação de seletor, com o seletor citado na mensagem.
- Container sem `requests` ou `limits` de CPU e memória → uma violação por container, incluindo init containers. *(premissa — confirme ou corrija)*
- Imagem fora de `registry.metacortex.io` → violação de registry; a conferência não verifica a imagem além disso.

### US02: Resolver regras que dependem do código do projeto

Como revisor, quero informar o projeto empacotado junto com o diretório, para que as regras que só o código esclarece deixem de ficar como "a confirmar".

**Rules:**

- Sem o projeto informado, as regras dependentes aparecem como "a confirmar", com a razão. *(premissa — confirme ou corrija)*
- Com o projeto, a conferência verifica se os endpoints de liveness e readiness existem na aplicação.
- Com o projeto, a conferência verifica se a aplicação usa a API do Kubernetes, para decidir se o token de ServiceAccount pode ficar desligado.
- Com o projeto, a conferência verifica se a aplicação escreve em caminhos que exigem volume `emptyDir` quando o sistema de arquivos é somente leitura.
- Com o projeto, `terminationGracePeriodSeconds` de workers que processam mensagem longa fica como "a confirmar" para revisão humana.

**Edge cases:**

- Caminho de projeto inexistente → erro claro; a conferência dos manifests continua, com as regras dependentes em "a confirmar".
- Projeto sem endpoint de saúde encontrado → a conferência não afirma que o endpoint não existe; reporta "a confirmar" com a lista do que foi procurado. *(premissa — confirme ou corrija)*
- Projeto de stack não reconhecida → regras dependentes ficam "a confirmar", com a razão.

### US03: Barrar a esteira com o resultado da conferência

Como responsável pela esteira de deploy, quero um resultado claro de aprovado ou reprovado, para barrar manifest que viola obrigatório ou proibido sem discussão.

**Rules:**

- O resultado tem três estados: **reprovado** (ao menos uma violação obrigatória ou proibida), **aprovado com avisos** (só recomendados) e **aprovado** (nenhuma violação nem aviso).
- Pendência "a confirmar" conta como aviso e impede o estado "aprovado" limpo. *(premissa — confirme ou corrija)*
- Para a esteira, reprovado sai com código diferente de zero; aprovado, com zero. *(premissa — confirme ou corrija)*

**Edge cases:**

- Erro de leitura de qualquer arquivo → o resultado nunca é "aprovado", mesmo que os demais arquivos estejam conformes. *(premissa — confirme ou corrija)*

## 4. Fluxo de Negócio

Não incluído: a ramificação de estados está descrita de forma clara em US03.

## 5. Critérios de Aceite

### 5a. Critérios de aceite da feature

| Critério | Razão de negócio | Como verificar (observável) |
|----------|------------------|-----------------------------|
| Diretório com uma violação de cada regra mecânica obrigatória ou proibida é reprovado, com a regra citada | Violação proibida que passa vira incidente em cluster | Fixtures com uma violação conhecida por regra, executadas em teste automatizado |
| Manifest conforme ao padrão recebe "aprovado", sem violações falsas | Falso positivo derruba a confiança e trava a esteira | Fixture conforme ao padrão deve retornar "aprovado" |
| Diretório de até 50 manifests responde em menos de 10 segundos | A conferência roda na esteira de PR; acima disso o desenvolvedor não espera | Medir o tempo da execução sobre fixture de 50 manifests *(premissa — confirme ou corrija: limite e tamanho)* |
| Sem projeto informado, nenhuma regra dependente do código é aprovada | Aprovação silenciosa é exatamente o erro que a revisão existe para evitar | Executar sem projeto e verificar que as regras dependentes aparecem como "a confirmar" |
| Regra proibida não pode ser suprimida por configuração | Padrão não admite exceção a proibido | Tentar suprimir uma regra proibida e verificar que o resultado não muda |
| Reprovação sai com código diferente de zero, e aprovação com zero | A esteira barra sem discussão | Teste de pipeline com fixture reprovada e fixture aprovada |

### 5b. Métricas de sucesso

| Métrica | Baseline (fonte) | Meta | Prazo | Mín. aceitável | Responsável |
|---------|-------------------|------|-------|-----------------|-------------|
| Violações mecânicas que chegam à revisão humana por PR de manifests | A levantar: contagem em revisões de PR de manifests recentes (fonte: histórico de PRs) | Zero *(premissa — confirme ou corrija)* | 1 trimestre após o primeiro uso *(premissa — confirme ou corrija)* | Até 1 por PR *(premissa — confirme ou corrija)* | Plataforma |

**Regras:**
- Baseline sem fonte confiável está marcado como "A levantar", com responsável e prazo para obtenção.

## 6. Milestones

### Milestone 1: Barrar violações do padrão

**Por que é um marco:** a revisão passa a barrar, sem depender da atenção humana, tudo o que o padrão declara obrigatório ou proibido e que o código não precisa esclarecer. O revisor deixa de depender da memória para as regras mecânicas.

**Funcionalidades:** US01, US03

**Checklist de aceite** (marcado pelo Aprovador após a implementação):
- [ ] Diretório com violação de cada regra mecânica obrigatória ou proibida é reprovado com a regra citada
- [ ] Manifest conforme ao padrão recebe "aprovado", sem violações falsas
- [ ] Reprovação sai com código diferente de zero na esteira
- [ ] Regra proibida não pode ser suprimida por configuração
- [ ] Tempo de resposta dentro do limiar da seção 5a

**Aprovador:** Plataforma *(premissa — confirme ou corrija)*

### Milestone 2: Resolver regras com o código do projeto

**Por que é um marco:** com o projeto informado, as regras que dependem do código deixam de ficar em "a confirmar". O revisor deixa de checar à mão endpoints de saúde, chamadas à API do Kubernetes e caminhos de escrita.

**Funcionalidades:** US02

**Checklist de aceite** (marcado pelo Aprovador após a implementação):
- [ ] Com projeto informado, endpoints de liveness e readiness são verificados contra a aplicação
- [ ] Com projeto informado, a decisão sobre o token de ServiceAccount é verificada no código
- [ ] Com projeto informado, caminhos de escrita são cobertos por `emptyDir` quando o sistema de arquivos é somente leitura
- [ ] Sem projeto informado, nenhuma regra dependente é aprovada por omissão

**Aprovador:** Plataforma *(premissa — confirme ou corrija)*

## 7. Riscos e Dependências

| Risco | Impacto | Mitigação | Status |
|-------|---------|-----------|--------|
| Cobertura real do Trivy difere da hipótese, gerando duplicidade ou lacuna | Médio | Verificar a cobertura na versão instalada antes de fechar o catálogo | Pendente |
| Regra interpretada de forma errada (instância, UID exato, nome do container) gera falso positivo em massa | Alto | Decisões registradas na seção 9; validar com fixtures reais antes do uso | Pendente |
| Padrão contraditório sobre PDB | Baixo | Decisão registrada; pedir correção do wiki à Segurança & Compliance | Monitorando |
| Maioria das conferências sem projeto informado, deixando muitas pendências | Médio | US02 e documentação de uso deixando claro o projeto como entrada | Pendente |

**Dependências:**

| Dependência | Tipo | Status | Impacto se bloqueado |
|-------------|------|--------|----------------------|
| PRD 002 (Escrita) depende deste PRD | Interna | Pronto | Sem catálogo de regras, a escrita não tem o que gerar nem validar |
| Validação da classificação das regras pela Segurança & Compliance | Externa | A confirmar | Classificação errada muda o que é bloqueado |
| Trivy instalado na esteira | Externa | A verificar | Sem ele, a parte coberta pelo Trivy não roda |

## 8. Referências

- [Padrão de Manifests da Metacortex](/home/edson/Documentos/AIOPS/repos/desafio_3/pattern_metacortex.md) — fonte das regras; última revisão em 2026-07-29.

## 9. Registro de Decisões

- **2026-12-14:** A conferência opera sobre um diretório inteiro. Motivo: seletor, PDB e ServiceAccount cruzam objetos.
- **2026-12-14:** O rótulo `app.kubernetes.io/instance` deve ser igual ao namespace. Motivo: escolha do usuário, seguindo o exemplo do padrão.
- **2026-12-14:** O nome do container deve ser igual ao `app.kubernetes.io/name`. Motivo: escolha do usuário. O exemplo do padrão usa `api`, o que contraria a regra 1.3 e deve ser revisado no wiki.
- **2026-12-14:** `runAsUser` deve ser exatamente 10001. Motivo: escolha do usuário, seguindo o exemplo do bloco obrigatório.
- **2026-12-14:** PDB é obrigatório em produção com mais de uma réplica. Motivo: escolha do usuário. O texto do padrão diz "todo workload", mas o título diz recomendado; a contradição deve ser corrigida no wiki.
- **2026-12-14:** O Trivy não é reimplementado. Motivo: premissa de produto, a confirmar após a verificação de cobertura.

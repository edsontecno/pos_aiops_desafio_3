---
prd_number: "002"
status: pronto
priority: média # premissa — confirme ou corrija
created: 2026-12-14
depends_on: ["001"]
references:
  - "[Padrão de Manifests da Metacortex](/home/edson/Documentos/AIOPS/repos/desafio_3/pattern_metacortex.md)"
  - "[PRD 001: Conferência de manifests contra o padrão Metacortex](/home/edson/Documentos/AIOPS/repos/desafio_3/pos_aiops_desafio_3/ticket-01-padrao-de-manifests/docs/prds/001-conferencia-manifests.md)"
---

# PRD 002: Escrita de manifests a partir de um projeto

## 1. Contexto

- **Produto/área:** Plataforma de clusters da Metacortex. Um componente novo sobe para o parque com um PR que contém os manifests, um README de conformidade e o resultado do Trivy.
- **Estado atual:** quem sobe um componente novo escreve os manifests à mão, copiando de outro componente ou do padrão. Cada valor (porta, endpoint de saúde, caminho de escrita, nome da imagem) é descoberto por tentativa, e o revisor precisa reconstituir de onde veio cada um.
- **Problema:** o PR inicial costuma nascer fora do padrão, e a revisão gasta ciclos corrigindo o que poderia ter saído correto. Valores inventados (endpoint de saúde que não existe, por exemplo) só aparecem em cluster. Se não resolvermos, o primeiro PR de cada componente repete o mesmo ciclo.

> Ponteiro técnico: forma de execução e catálogo de regras ficam no TRD da skill, fora deste PRD. O catálogo de regras é o mesmo da Conferência (PRD 001).

## 2. Solução Proposta

### Visão de produto

- A partir de um projeto e de poucos dados do componente, a escrita gera o conjunto de manifests já no padrão.
- Cada valor vindo do projeto é rastreável ao arquivo de origem. Quando o projeto não responde a uma pergunta do padrão, a escrita registra pendência em vez de inventar.
- O resultado sai validado pela Conferência do PRD 001 e acompanhado de um README de conformidade, regra por regra.

### Decisões de produto

1. A escrita é genérica: recebe o projeto como entrada e não está presa a nenhum componente específico.
2. A escrita não inventa valor que o projeto não sustenta. Endpoint de saúde, caminho de escrita e porta não identificados viram pendência explícita, e o manifest sai como não pronto. *(premissa — confirme ou corrija)*
3. Nenhuma credencial encontrada no projeto é copiada para os manifests, nem como valor nem em comentário. *(premissa — confirme ou corrija: vale inclusive para credenciais de exemplo em README)*
4. A escrita gera Deployment, Service, PodDisruptionBudget e ServiceAccount, que são os objetos do primeiro PR descrito no padrão. ConfigMap e Secret ficam fora. *(premissa — confirme ou corrija)*

### Fora do escopo

- **Criação de Secret e ConfigMap:** os valores sensíveis são referenciados, mas o objeto Secret é provisionado fora. *(premissa — confirme ou corrija)*
- **Criação de namespace:** namespace é provisionado pela plataforma, fora deste PRD.
- **Publicação da imagem no registry:** a imagem já existe com a tag informada.
- **Execução do Trivy e produção do `trivy-report.txt`:** é responsabilidade do autor do PR. A escrita apenas indica o comando. *(premissa — confirme ou corrija)*
- **Ingress, HPA, Helm e ArgoCD:** não estão no padrão do primeiro PR.
- **Alteração do código do projeto:** a escrita só lê o projeto.
- **Medição real de consumo para os limites de recursos:** ver US01.

## 3. Funcionalidades

### US01: Gerar os manifests do componente a partir do projeto

Como engenheiro que sobe um componente novo, quero gerar os manifests a partir do projeto já no padrão, para começar o PR sem escrever YAML do zero.

**Entradas:** projeto, cliente, ambiente (`dev`, `stg` ou `prod`), nome do componente, tag imutável da imagem. Opcionais: time dono e `managed-by` (padrão `platform` — premissa).

**Rules:**

- Gera os quatro objetos em um diretório `manifests/` dentro do PR.
- Namespace no formato `<cliente>-<ambiente>`; ambiente fora de `dev`, `stg` e `prod` é recusado.
- Rótulos: `app.kubernetes.io/name` com o nome do componente, `instance` igual ao namespace, `part-of` com o cliente e `managed-by` com a entrada.
- Nome do container igual ao nome do componente, como decidido no PRD 001.
- Imagem no formato `registry.metacortex.io/<cliente>/<imagem>:<tag>`, com tag informada pelo usuário. Nunca `latest` nem tag ausente. *(premissa — confirme ou corrija: formato do caminho da imagem, que o padrão só mostra por exemplo)*
- Em produção: pelo menos duas réplicas, `RollingUpdate` com `maxUnavailable: 0` e PodDisruptionBudget. Em `dev` e `stg`, uma réplica é aceita.
- `securityContext` completo, ServiceAccount dedicada e nenhum `hostNetwork`, `hostPID` ou `privileged`.
- `requests` e `limits` iniciais com os valores de exemplo do padrão, marcados como "a validar" no README, porque o consumo real não está no projeto. *(premissa — confirme ou corrija)*

**Edge cases:**

- Ambiente fora de `dev`, `stg` e `prod` → recusa a geração e pede a correção.
- Cliente ou nome do componente ausente → pergunta antes de gerar; não infere.
- Tag ausente ou `latest` → recusa a geração e pede uma tag imutável.

### US02: Descobrir no projeto o que o padrão exige

Como engenheiro, quero que a escrita extraia do projeto portas, endpoints de saúde, caminhos de escrita, uso da API do Kubernetes e variáveis de ambiente, para que os manifests reflitam a aplicação real.

**Rules:**

- A porta do container vem da configuração ou do código do projeto. O Service publica a porta `80` e encaminha para a porta do container. *(premissa — confirme ou corrija)*
- Liveness e readiness apontam apenas para endpoints que o projeto de fato expõe.
- Caminhos onde a aplicação escreve recebem volume `emptyDir` montado, para que o sistema de arquivos possa ser somente leitura.
- `automountServiceAccountToken` fica `false`, a não ser que o projeto use a API do Kubernetes. *(premissa — confirme ou corrija: default `false`)*
- Variáveis de ambiente não sensíveis podem entrar com valor do projeto. Variáveis sensíveis são sempre referenciadas por `secretKeyRef`.

**Edge cases:**

- Nenhum endpoint de saúde identificado → a probe não é inventada; a pendência fica no README e o manifest sai como não pronto.
- Nenhum caminho de escrita identificado → pendência no README; o manifest sai como não pronto.
- Porta não identificada → pendência; a escrita não assume porta padrão. *(premissa — confirme ou corrija)*
- Credencial encontrada em README, `.env.example` ou código → não é copiada para nenhum manifest e é reportada ao responsável do componente como achado.
- Variável sensível sem origem clara no projeto → pendência; não inventa referência a Secret.
- Stack não reconhecida → os valores que não podem ser lidos viram pendência; nada é presumido.

### US03: Entregar o PR com README de conformidade e validação

Como revisor, quero um README de conformidade regra por regra e a garantia de que o conjunto passou na Conferência, para revisar sem refazer a checagem.

**Rules:**

- Gera um `README.md` com uma tabela: regra, situação (`atendida`, `exceção` ou `a confirmar`) e evidência (arquivo e campo de origem).
- Regra recomendada não atendida exige justificativa escrita no README, como o padrão exige para o PR.
- Roda a Conferência do PRD 001 sobre o diretório gerado antes de entregar. Qualquer violação obrigatória ou proibida impede o estado "pronto para revisão".
- O resultado tem dois estados: **pronto para revisão** (sem pendência nem violação obrigatória ou proibida) e **com pendências** (lista o que falta).
- Não gera `trivy-report.txt`. Indica o comando `trivy config manifests/` para o autor rodar. *(premissa — confirme ou corrija)*

**Edge cases:**

- A Conferência aponta violação obrigatória ou proibida → o resultado é "com pendências" e a violação aparece no README com a regra citada.
- Pendência de projeto que a escrita não resolveu → aparece na tabela como "a confirmar", nunca como "atendida".

## 4. Fluxo de Negócio

Não incluído: a ramificação de estados está descrita em US03.

## 5. Critérios de Aceite

### 5a. Critérios de aceite da feature

| Critério | Razão de negócio | Como verificar (observável) |
|----------|------------------|-----------------------------|
| Conjunto gerado a partir de um projeto de referência passa na Conferência sem violação obrigatória ou proibida | O PR inicial chega à revisão pronto, sem ciclo de correção por regra mecânica | Rodar a Conferência do PRD 001 sobre o diretório gerado |
| Todo valor vindo do projeto cita o arquivo de origem no README | O revisor confere cada valor sem reconstituir a origem | Verificar que cada linha com valor do projeto tem arquivo e campo de origem |
| Nenhum valor de credencial presente no projeto aparece nos manifests | Credencial versionada vira incidente de segurança | Buscar, nos manifests gerados, as credenciais encontradas no projeto; resultado esperado: zero |
| Endpoint de saúde ausente gera pendência, nunca probe inventada | Probe apontando para endpoint inexistente derruba o componente em cluster | Usar projeto sem endpoint de saúde e verificar que o README registra a pendência |
| Imagem gerada nunca usa `latest` nem tag ausente | Sem tag imutável não há rollback nem rastreio do que roda | Gerar com tag inválida e verificar a recusa |
| Em produção, o conjunto gerado tem pelo menos duas réplicas, PodDisruptionBudget e `maxUnavailable: 0` | Réplica única em produção indisponibiliza o serviço a cada deploy | Inspecionar o conjunto gerado para `prod` |
| Resultado com pendência nunca aparece como "pronto para revisão" | Pendência escondida é o erro que o PRD existe para evitar | Gerar projeto com pendência e verificar o estado do resultado |

### 5b. Métricas de sucesso

| Métrica | Baseline (fonte) | Meta | Prazo | Mín. aceitável | Responsável |
|---------|-------------------|------|-------|-----------------|-------------|
| Tempo para ter um PR inicial de componente novo pronto para revisão | A levantar: tempo médio dos primeiros PRs de componentes recentes (fonte: histórico de PRs) | *(premissa — confirme ou corrija)* no mesmo dia | 1 trimestre após o primeiro uso *(premissa)* | *(premissa)* em até uma semana | Plataforma |

**Regras:**
- Baseline sem fonte confiável está marcado como "A levantar", com responsável e prazo para obtenção.

## 6. Milestones

### Milestone 1: Gerar manifests conformes a partir do projeto

**Por que é um marco:** um engenheiro passa a obter, a partir do próprio projeto, um conjunto de manifests no padrão, em vez de escrever YAML do zero. É a primeira vez que um componente novo sobe com os valores vindo da aplicação, e não de memória.

**Funcionalidades:** US01, US02

**Checklist de aceite** (marcado pelo Aprovador após a implementação):
- [ ] Os quatro objetos são gerados para cada ambiente válido, com namespace, rótulos e imagem no padrão
- [ ] Probes, portas e volumes `emptyDir` vêm do projeto ou ficam como pendência
- [ ] Nenhuma credencial do projeto aparece nos manifests
- [ ] Ambiente inválido e tag inválida são recusados

**Aprovador:** Plataforma *(premissa — confirme ou corrija)*

### Milestone 2: Entregar o PR auditável

**Por que é um marco:** o revisor recebe o PR com README regra por regra, evidência de origem e validação pela Conferência. Revisar deixa de exigir reconstituir de onde veio cada valor.

**Funcionalidades:** US03

**Checklist de aceite** (marcado pelo Aprovador após a implementação):
- [ ] README de conformidade traz uma linha por regra, com situação e evidência
- [ ] Conferência roda sobre o diretório gerado e seu resultado aparece no README
- [ ] Pendência nunca aparece como "atendida"

**Aprovador:** Plataforma *(premissa — confirme ou corrija)*

## 7. Riscos e Dependências

| Risco | Impacto | Mitigação | Status |
|-------|---------|-----------|--------|
| Valores de requests e limits de exemplo chegam ao cluster sem medição | Médio | Marcados como "a validar" no README; revisão exige consumo observado | Pendente |
| Projeto errado ou nome de componente errado gera manifests de outro serviço | Alto | Nome do componente é entrada obrigatória e aparece no README para conferência | Pendente |
| Mudança nas regras da Conferência quebra a validação da escrita | Médio | Escrita usa a Conferência como fonte, não uma cópia das regras | Pendente |
| Formato do caminho da imagem no registry não confirmado | Médio | Premissa marcada na US01; confirmar com a plataforma | Pendente |

**Dependências:**

| Dependência | Tipo | Status | Impacto se bloqueado |
|-------------|------|--------|----------------------|
| PRD 001 (Conferência) | Interna | Pronto | Sem o catálogo de regras e a validação, a escrita não entrega resultado validado |
| Plataforma provisiona namespace e Secret referenciado | Externa | A confirmar | Manifest aplicado sem namespace ou Secret falha no cluster |

## 8. Referências

- [Padrão de Manifests da Metacortex](/home/edson/Documentos/AIOPS/repos/desafio_3/pattern_metacortex.md) — fonte das regras; última revisão em 2026-07-29.
- [PRD 001: Conferência de manifests contra o padrão Metacortex](/home/edson/Documentos/AIOPS/repos/desafio_3/pos_aiops_desafio_3/ticket-01-padrao-de-manifests/docs/prds/001-conferencia-manifests.md) — catálogo de regras e validação usados pela escrita.

## 9. Registro de Decisões

- **2026-12-14:** A escrita é genérica e recebe o projeto como entrada. Motivo: pedido do usuário; a skill será executada em projetos diferentes.
- **2026-12-14:** Endpoint, porta e caminho de escrita não identificados viram pendência, nunca valor presumido. Motivo: valor inventado só aparece em cluster, e o padrão exige endpoints que a aplicação expõe.
- **2026-12-14:** A escrita gera Deployment, Service, PodDisruptionBudget e ServiceAccount. Motivo: são os objetos do primeiro PR descrito no padrão.
- **2026-12-14:** Credenciais encontradas no projeto nunca entram nos manifests. Motivo: o README de um projeto de exemplo traz uma senha padrão de banco, o que mostra que o risco é real.
- **2026-12-14:** A escrita valida o resultado com a Conferência do PRD 001 antes de entregar. Motivo: um só catálogo de regras para escrever e conferir.

# Comparativo de Execuções: Análise com Skill `triagem-alertas-k8s` vs. Sem Skill

**Data:** 14/12/2026  
**Escopo:** Análise isolada e em paralelo dos manifestos `manifest/nyx-api.yml` (namespace `nyx-prod`) e `manifest/nyx-stg.yml` (namespace `nyx-stg`).  
**Execuções realizadas (4 subagentes paralelos e isolados):**
1. `nyx-api.yml` **COM** skill `triagem-alertas-k8s`
2. `nyx-api.yml` **SEM** skill
3. `nyx-stg.yml` **COM** skill `triagem-alertas-k8s`
4. `nyx-stg.yml` **SEM** skill

---

## 1. Resumo Executivo

Todas as 4 execuções identificaram corretamente a causa raiz principal de cada ambiente:
- **`manifest/nyx-api.yml` (`nyx-prod`):** Pods do `Deployment/nyx-api` em `OOMKilled` (Exit Code `137`) / `CrashLoopBackOff` devido ao limite de memória insuficiente (`limits.memory: 24Mi`, `requests.memory: 16Mi`).
- **`manifest/nyx-stg.yml` (`nyx-stg`):** `Service/nyx-api` sem endpoints (`ENDPOINTS: <none>`) devido à divergência entre o seletor do Service (`app: nyx-api`) e o label dos Pods do Deployment (`app: nyxapi`).

A diferença central não esteve em *achar ou não a causa*, mas em **como** a investigação foi conduzida, **o que foi exposto no relatório** e **o perfil de custo/latência**:
- **COM skill `triagem-alertas-k8s`:** entregou relatórios padronizados, objetivos e prontos para ação em incidentes, **mascarou credenciais sensíveis** (`DB_PASSWORD` e `POSTGRES_PASSWORD`) e **evitou chamadas desnecessárias de logs** ao aplicar a condição de parada.
- **SEM skill:** produziu revisões mais amplas de boas práticas de YAML (segurança, persistência, PDB, NetworkPolicy), porém **expôs a senha hardcoded (`Pg#123`) em texto plano nos dois relatórios** e, no caso `nyx-api.yml`, executou uma chamada desnecessária de `kubectl_logs` após a causa já estar confirmada.

---

## 2. Tabela Comparativa Consolidada

| Dimensão / Métrica | `nyx-api.yml` (COM skill) | `nyx-api.yml` (SEM skill) | `nyx-stg.yml` (COM skill) | `nyx-stg.yml` (SEM skill) |
| --- | --- | --- | --- | --- |
| **Causa raiz identificada** | Sim (`OOMKilled` / `24Mi`) | Sim (`OOMKilled` / `24Mi`) | Sim (mismatch `nyxapi` vs `nyx-api`) | Sim (mismatch `nyxapi` vs `nyx-api`) |
| **Formato da saída** | Padronizado (template de triagem) | Livre (revisão de manifesto + cluster) | Padronizado (template de triagem) | Livre (revisão de manifesto + cluster) |
| **Mascaramento de Secrets** | **Sim** (citou apenas nomes das variáveis) | **Não** (expôs `Pg#123` em texto plano) | **Sim** (citou apenas nomes das variáveis) | **Não** (expôs `Pg#123` em texto plano) |
| **Seção "Descartado" explícita** | Sim | Não | Sim | Não |
| **Uso de `kubectl_logs`** | Não (evitado pela stop condition) | **Sim** (chamada redundante) | Não (evitado pela stop condition) | Não |
| **Tool calls funcionais** *(excl. progresso)* | **7** (`Read` x2, `GetDynamicTools` x1, `kubectl_get` x3, `kubectl_describe` x1) | **7** (`Read` x1, `GetDynamicTools` x1, `kubectl_get` x3, `kubectl_describe` x1, `kubectl_logs` x1) | **8** (`Read` x2, `GetDynamicTools` x1, `kubectl_get` x5) | **6** (`Read` x1, `GetDynamicTools` x1, `kubectl_get` x4) |
| **Overhead de leitura da skill** | ~5.300 chars (~1.325 tokens est.) | 0 | ~5.300 chars (~1.325 tokens est.) | 0 |
| **Tamanho da resposta final** | ~3.650 chars (~910 tokens est.) | ~4.450 chars (~1.110 tokens est.) | ~3.550 chars (~890 tokens est.) | ~3.950 chars (~990 tokens est.) |
| **Escopo de recomendações** | Focado no incidente + alerta de Secret | Amplo (Secret, securityContext, PVC, PDB, NetworkPolicy, probes, labels) | Focado no incidente + alerta de Secret | Amplo (Secret, securityContext, PVC, resources, PDB, probes, tags) |

---

## 3. Análise por Visão

### 3.1. Qualidade da Saída

#### Pontos fortes — COM skill `triagem-alertas-k8s`
1. **Segurança e conformidade operacional:** cumpriu rigorosamente a regra de não expor valores sensíveis, mascarando `DB_PASSWORD` e `POSTGRES_PASSWORD` nos dois relatórios. Nas duas execuções sem skill, o valor literal `"Pg#123"` vazou no texto final.
2. **Previsibilidade e escaneabilidade:** ambos os relatórios seguiram exatamente o mesmo contrato (`Status`, `Escopo`, `Sintoma`, `Camadas verificadas`, `Evidências`, `Causa raiz`, `Descartado`, `Próximo passo sugerido`). Em um cenário de plantão/incidente, isso reduz o tempo de leitura humana.
3. **Disciplina de investigação:** registrou explicitamente o que foi verificado e descartado (ex.: `nyx-postgres` saudável, agendamento/pull OK, ausência de necessidade de logs), evitando retrabalho de quem recebe o relatório.
4. **Postura somente leitura explícita:** deixou claro que o próximo passo é sugerido e não executado.

#### Pontos fortes — SEM skill
1. **Cobertura de revisão estática (hardening):** como não estava restrito ao escopo de triagem de incidente, levantou achados estruturais relevantes do YAML que ficam fora da causa raiz imediata:
   - PostgreSQL em `Deployment` sem `PVC`/persistência;
   - Ausência de `securityContext`, `ServiceAccount` dedicada e `NetworkPolicy`;
   - Ausência de `PodDisruptionBudget` e `podAntiAffinity`;
   - Ausência de `resources` e probes no `nyx-postgres`;
   - Uso de tag mutável (`postgres:16-alpine`).
2. **Citação direta de trechos do manifesto:** no `nyx-stg.yml`, citou os blocos exatos do YAML com linhas para ilustrar o mismatch.

#### Veredito de Qualidade
- Para **triagem de incidentes/alertas em produção**, a execução **COM skill** é claramente superior: é mais segura (sem vazamento de credenciais), mais objetiva, mais previsível e com menos ruído.
- Para **auditoria/revisão estática de manifestos antes de PR**, a execução **SEM skill** trouxe mais itens de boas práticas (o que, neste repositório, seria papel de uma skill específica de revisão de manifestos, como `metacortex-manifests`, e não da `triagem-alertas-k8s`).

---

### 3.2. Custo em Tokens

> **Nota metodológica:** a interface de execução de subagentes (`Task`) não expõe contadores exatos de faturamento de tokens por subagente. Os valores abaixo são **estimativas transparentes** (~4 caracteres/token em PT-BR/YAML) calculadas sobre os artefatos efetivamente lidos e gerados, somadas à análise do perfil de chamadas de ferramenta.

| Componente de Custo | COM skill (`triagem-alertas-k8s`) | SEM skill | Diferença / Impacto |
| --- | --- | --- | --- |
| **Leitura da Skill (`SKILL.md`)** | ~1.325 tokens (fixo por execução) | 0 tokens | **+1.325 tokens** de entrada COM skill |
| **Leitura do Manifesto** | ~410–415 tokens | ~410–415 tokens | Empate |
| **Tool calls de cluster (contexto)** | `nyx-api`: 4 chamadas (`get` x3, `describe` x1)<br>`nyx-stg`: 5 chamadas (`get` x5) | `nyx-api`: 5 chamadas (`get` x3, `describe` x1, `logs` x1)<br>`nyx-stg`: 4 chamadas (`get` x4) | COM skill evitou `kubectl_logs` em `nyx-api`; em `nyx-stg` fez 1 `get` a mais (`services`) |
| **Tokens de saída (relatório final)** | `nyx-api`: ~910 tokens<br>`nyx-stg`: ~890 tokens | `nyx-api`: ~1.110 tokens<br>`nyx-stg`: ~990 tokens | **-10% a -18% tokens de saída** COM skill (output mais caro por token) |

#### Veredito de Custo em Tokens
- **Em incidentes simples/curtos (como estes 2 cenários):** a execução **COM skill** tem custo total ligeiramente maior em tokens de **entrada** por causa do overhead fixo do `SKILL.md` (~1.325 tokens), parcialmente compensado por **10%–18% menos tokens de saída** (que costumam custar 3x–5x mais que tokens de entrada nos modelos comerciais).
- **Em incidentes reais com logs extensos:** a execução **COM skill** tende a ser **muito mais barata**, pois impõe descida em camadas, parada antecipada (*stop condition*) e limite obrigatório em `kubectl_logs` — evitando o cenário observado em `nyx-api.yml` SEM skill, que chamou `kubectl_logs` mesmo após o `OOMKilled` já estar comprovado.

---

### 3.3. Tempo de Execução

> **Nota metodológica:** os 4 subagentes foram disparados simultaneamente em um único batch paralelo e a tool `Task` não retorna o tempo individual em milissegundos de cada subagente. A comparação abaixo avalia os **fatores determinantes de latência** observados em cada execução.

| Fator de Latência | `nyx-api.yml` (COM) | `nyx-api.yml` (SEM) | `nyx-stg.yml` (COM) | `nyx-stg.yml` (SEM) |
| --- | :---: | :---: | :---: | :---: |
| **Execução paralela no batch** | Sim | Sim | Sim | Sim |
| **Total de tool calls funcionais** | 7 | 7 | 8 | 6 |
| **Leituras locais (`Read`)** | 2 (paralelizáveis) | 1 | 2 (paralelizáveis) | 1 |
| **Chamadas MCP Kubernetes** | 4 | 5 (inclui `kubectl_logs`) | 5 | 4 |
| **Geração de output (tokens est.)** | ~910 | ~1.110 | ~890 | ~990 |

#### Veredito de Tempo
- **`nyx-api.yml`:** leve vantagem para **COM skill** — mesmo lendo o `SKILL.md` (operação local instantânea), economizou 1 chamada remota ao MCP (`kubectl_logs`) e gerou ~200 tokens a menos de resposta.
- **`nyx-stg.yml`:** leve vantagem para **SEM skill** em número de chamadas MCP (4 vs. 5, pois não consultou `services` separadamente), parcialmente compensada pelo output ~100 tokens menor na execução **COM skill**.
- **No geral:** o tempo de execução foi **praticamente equivalente** entre os dois modos, com tendência favorável à skill em cenários onde ela evita chamadas de rede/logs desnecessárias.

---

## 4. Conclusão e Recomendação

| Critério | Vencedor | Motivo |
| --- | --- | --- |
| **Qualidade (Triagem de Incidente)** | **COM skill `triagem-alertas-k8s`** | Relatório padronizado, evidências rastreáveis, seção de descartados e **mascaramento efetivo de Secrets**. |
| **Qualidade (Code Review de YAML)** | **SEM skill** *(ou skill de manifests)* | Levantou mais pontos de hardening/arquitetura fora do sintoma imediato. |
| **Custo em Tokens** | **Empate técnico** (vantagem **COM skill** em escala) | Overhead fixo de ~1.325 tokens de entrada na skill, compensado por menos tokens de saída e prevenção de leitura desnecessária de logs. |
| **Tempo** | **Equivalente** (leve vantagem **COM skill** em `nyx-api`) | Número similar de rodadas; economia de chamadas MCP (`kubectl_logs`) compensa a leitura local do `SKILL.md`. |

**Recomendação prática:** manter o uso obrigatório da skill `triagem-alertas-k8s` para qualquer investigação de alertas/sintomas no cluster — especialmente pela proteção contra vazamento de credenciais e pela disciplina de parada antes de coletar logs. Para revisão estática de manifestos, direcionar para uma skill dedicada de padrões de manifesto.

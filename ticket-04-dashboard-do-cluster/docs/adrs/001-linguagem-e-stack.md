# ADR-001: Linguagem e Stack

- **Status:** Aceito
- **Data:** 2026-12-15

## Contexto

O dashboard será executado localmente na estação de trabalho do operador e mantido por um time de infraestrutura/plataforma, que precisa de baixa barreira de manutenção, setup rápido e poucas peças móveis.

## Decisão

Adotar **Python** para backend e **Streamlit** para o frontend, tudo em um **único projeto**.

## Alternativas Consideradas

### 1. Python + Streamlit (Escolhida)
- **O que se ganha:** linguagem amplamente dominada por times de infra/SRE; um único processo e um único repositório sem build frontend (npm/webpack); componentes prontos para tabelas, filtros, badges e polling (`@st.fragment(run_every=...)`).
- **O que se perde:** menor controle fino de layout/CSS comparado a uma SPA dedicada; modelo reativo do Streamlit exige cuidado para não reexecutar consultas desnecessárias fora de fragmentos.

### 2. Go + `net/http` + HTML/HTMX (Descartada)
- **O que se ganha:** binário único sem dependência de runtime; excelente integração nativa com `client-go` e baixíssimo consumo de memória.
- **O que se perde:** exige manter templates HTML/CSS e handlers HTTP manualmente; curva de contribuição maior para membros do time de infra que não escrevem Go no dia a dia.

### 3. FastAPI (Python) + React/TypeScript (Descartada)
- **O que se ganha:** separação clara entre API REST e frontend rico, com total liberdade de UI e estado no navegador.
- **O que se perde:** dois ecossistemas (Python + Node/npm), dois processos ou etapa de build/empacotamento para uma ferramenta local de triagem rápida, aumentando custo de manutenção sem ganho proporcional.

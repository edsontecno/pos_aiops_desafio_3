# ADR-003: Estratégia de Atualização da Tela

- **Status:** Aceito
- **Data:** 2026-12-15

## Contexto

Durante uma triagem, o operador precisa acompanhar mudanças de estado (ex.: pod saindo de `ContainerCreating` para `CrashLoopBackOff` ou novo evento `Warning`) sem sobrecarregar o `kube-apiserver` nem introduzir complexidade excessiva de concorrência.

## Decisão

Adotar **polling em intervalo fixo de 30 segundos** usando `@st.fragment(run_every="30s")` no Streamlit, complementado por um **botão de atualização manual** para recarga imediata.

## Alternativas Consideradas

### 1. Polling a cada 30 segundos + botão manual (Escolhida)
- **O que se ganha:** carga muito baixa e previsível no `kube-apiserver` (5–6 chamadas `LIST` leves escopadas a 1 namespace a cada 30s); implementação simples e determinística no modelo do Streamlit; degradação natural em caso de falha de rede ou credencial expirada.
- **O que se perde:** atraso de até 30 segundos para refletir mudanças espontâneas (mitigado pelo botão de atualização manual).

### 2. Consulta sob demanda apenas (Descartada)
- **O que se ganha:** menor carga possível no `kube-apiserver` e simplicidade máxima.
- **O que se perde:** durante um incidente ativo, obriga o operador a clicar manualmente em "Atualizar" repetidas vezes, reduzindo o valor do dashboard como painel vivo de triagem.

### 3. Watch / Informers em tempo real (Descartada)
- **O que se ganha:** atualização quase instantânea com baixo tráfego contínuo após o `LIST` inicial.
- **O que se perde:** exige gerenciar múltiplas conexões long-lived, reconexão com `resourceVersion` expirado (`410 Gone`), cache concorrente em memória e sincronização com sessões do Streamlit — complexidade desproporcional para um dashboard local de um único namespace.

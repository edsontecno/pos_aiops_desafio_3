# ADR-005: Recorte da Primeira Fatia

- **Status:** Aceito
- **Data:** 2026-12-15

## Contexto

O dashboard precisa entregar valor imediato na triagem inicial sem inflar o escopo com funcionalidades secundárias que atrasariam a validação contra o cluster real.

## Decisão

Restringir a primeira fatia exatamente ao **conjunto mínimo definido no `descricao.md`**:
- Contexto corrente fixo no startup;
- Namespaces (com fallback em `403` para o namespace do contexto + input manual);
- Pods (fase, `Pronto (K8s)`, reinícios, motivo de falha, indicação de ausência de `readinessProbe`);
- Deployments (`ready/desired` e condição `Available`);
- Services + status de endpoint via `EndpointSlice`;
- Eventos recentes do namespace;
- Filtro por namespace, busca por nome e polling de 30s;
- Tratamento gracioso dos 3 cenários de falha + garantia verificável de somente leitura.

## Alternativas Consideradas

### 1. Escopo mínimo fiel ao `descricao.md` (Escolhida)
- **O que se ganha:** entrega rápida, testável de ponta a ponta contra `kube-news` e `fake-shop`, foco total em confiabilidade, semântica honesta de prontidão e tratamento de falhas de ambiente.
- **O que se perde:** recursos avançados de investigação profunda (como logs e describe completo) continuam sendo feitos no terminal.

### 2. Incluir logs de pods e visualização de YAML na primeira fatia (Descartada)
- **O que se ganha:** reduz ainda mais a necessidade de abrir o terminal em investigações intermediárias.
- **O que se perde:** aumenta superfície de permissões RBAC (`pods/log`), risco de vazamento acidental de segredos em tela e complexidade de UI antes de validar o núcleo de triagem.

### 3. Incluir métricas de CPU/Memória (`metrics-server`) na primeira fatia (Descartada)
- **O que se ganha:** visão imediata de saturação de recursos junto com `OOMKilled`.
- **O que se perde:** cria dependência externa do `metrics-server` (que nem sempre está instalado em clusters locais/dev) e foge do objetivo principal de substituir os 6–10 comandos básicos de estado do namespace.

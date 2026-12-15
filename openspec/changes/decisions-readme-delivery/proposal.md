## Why

A entrega é avaliada clonando o fork, subindo do zero, repetindo os seis incidentes pela borda, rodando o gate contra a main e a v1-baseline e conferindo se tudo bate com os documentos. Decisão não escrita vira opinião, e decisão escrita sem evidência vira enfeite (requisito 8). Esta mudança fecha a entrega: README com as seções obrigatórias, ADRs coerentes com o código, os links das execuções do CI (aprovada e reprovada por correção desfeita) e a verificação final num clone limpo.

## What Changes

- `README.md` substituído pelo da entrega, com as seções obrigatórias: Visão geral, Como rodar (production, development, suíte, gate e testes unitários), Incidentes (link + uma linha por INC), Observabilidade (spans/atributos, política de captura, onde está a redação), Gate e CI (regras, formato do relatório, dois links de execução) e Mapa de decisões (tabela ADR × nível × resumo).
- Revisão dos ADRs 0001–0007: todos com a linha `Nível:`, contexto, opções, decisão, consequências e evidência; os de incidente citam o incidente e os ids da suíte.
- PR de demonstração que desfaz a correção do INC-01, com o workflow reprovado; link no README. O PR não é mergeado.
- `docs/incidents/INC-0N.md` finalizados (ADR + ids confirmados).
- Verificação final: o roteiro do avaliador completo (passos 1 a 9) num clone limpo do fork.

## Capabilities

### New Capabilities
- `delivery-docs`: README da entrega, consistência ADR × código × suíte e verificação de ponta a ponta.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- `README.md`, `docs/adr/*.md`, `docs/incidents/*.md`, `docs/threat-model.md` (só revisão).
- Branch `demo/reverte-correcao-inc01` e um PR aberto no fork.
- Nenhuma alteração funcional em `app/` (exceto se a verificação final achar defeito: nesse caso, corrigir na mudança de origem e rodar o gate de novo).

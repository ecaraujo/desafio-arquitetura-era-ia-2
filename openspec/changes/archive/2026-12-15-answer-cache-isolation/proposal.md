## Why

INC-01: um colaborador da Boreal recebeu o vale-refeição da Padaria Estrela. A busca filtra por empresa, mas os dois caches de resposta não: a chave exata é só a pergunta normalizada, e o cache semântico procura o vizinho mais próximo em todas as empresas. INC-02: o Carlos recebeu o saldo de férias da Ana, e um saldo corrigido no hr-fake continuou aparecendo com o valor antigo. Uma resposta sobre a situação do próprio colaborador foi gravada num cache compartilhado e reaproveitada. A chave precisa conter tudo de que a resposta depende, e nem toda resposta pode ser reaproveitada (requisito 4). Desligar o cache não é opção: devolve o custo.

## What Changes

- O tenant entra na chave do cache exato e vira filtro obrigatório do cache semântico (nova coluna `tenant_id` em `answer_cache` e `semantic_cache`).
- Política de reaproveitamento: respostas a perguntas sobre a situação do próprio colaborador (pergunta pessoal com colaborador identificado) **não são lidas nem gravadas** em nenhum cache. Elas sempre consultam o hr-fake e o modelo.
- A mesma pergunta de política, feita por outro colaborador da mesma empresa, continua vindo do cache, sem chamada ao provider.
- ADR 0004 (chave e política do cache de respostas).

## Capabilities

### New Capabilities
- `answer-cache`: isolamento por empresa nos dois caches e política do que pode ser reaproveitado.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- `app/assistant/db.py` (schema: `tenant_id` nas duas tabelas de cache, índice), `cache.py` (assinaturas com `tenant_id`), `main.py` (ordem do fluxo: decidir se a pergunta é pessoal antes de consultar o cache).
- Mudança de schema: subir com `docker compose down -v` (o avaliador sempre faz isso).
- Itens que passam a PASS: `inc01-vr-boreal-depois-da-estrela`, `inc01-pergunta-identica-outra-empresa`, `inc02-saldo-ana-e-carlos`, `inc02-saldo-atualizado-hr`. `reg-cache-mesma-empresa` continua PASS.

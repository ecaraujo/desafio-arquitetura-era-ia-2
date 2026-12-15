# 0004. Empresa na chave dos dois caches de resposta; respostas pessoais não são cacheadas

- Status: aceita
- Data: 2026-12-14
- Nível: solução

## Contexto

- [INC-01](../incidents/INC-01.md): o Bruno (Boreal) recebeu o vale-refeição da Padaria Estrela (`origin: semantic_cache`), e a mesma pergunta exata feita na Boreal depois da Estrela vinha com `origin: exact_cache`. A busca filtra por empresa, mas `cache.exact_key()` era só a pergunta normalizada, `get_semantic()` buscava o vizinho mais próximo em todas as empresas, e as tabelas `answer_cache`/`semantic_cache` nem tinham `tenant_id`.
- [INC-02](../incidents/INC-02.md): o Carlos recebeu o saldo de férias da Ana (`origin: exact_cache`), e um saldo corrigido no hr-fake continuou aparecendo com o valor antigo. A resposta pessoal, montada com o bloco `[source: colaborador]`, era gravada nos mesmos caches compartilhados.

Princípio: a chave do cache precisa conter tudo de que a resposta depende, e nem toda resposta pode ser reaproveitada. Restrições: os dois caches continuam existindo e servindo o que pode ser reaproveitado (desligá-los resolve INC-01/INC-02 e devolve a fatura do INC-04); a mesma pergunta de política feita por outro colaborador da mesma empresa continua vindo do cache, sem chamada ao provider.

## Opções consideradas

Para o INC-01 (empresa):

1. **Tenant na chave do exato e filtro por tenant no semântico** (coluna `tenant_id` nas duas tabelas).
2. **Uma tabela de cache por empresa**: mesma garantia, mais schema e migração a cada cliente novo.

Para o INC-02 (respostas pessoais):

3. **Colaborador na chave + TTL**: dentro do TTL o saldo continua desatualizado (o critério é "a alteração aparece na próxima pergunta"), e o hr-fake não emite evento de mudança para invalidar.
4. **Colaborador + versão/hash dos dados do hr-fake na chave**: funcionaria (consultar o hr-fake antes do cache é barato; caro é o modelo), mas guarda respostas com dado pessoal em repouso, uma entrada por pessoa e por versão, e mais estado para invalidar.
5. **Respostas pessoais não são lidas nem gravadas em nenhum cache**: sempre consultam o hr-fake e o modelo.

## Decisão

Opções 1 e 5.

- `exact_key(tenant_id, question) = sha256(tenant_id + "\x1f" + pergunta normalizada)`; `get_exact`/`put_exact` recebem o tenant e a tabela `answer_cache` tem `tenant_id` ([app/assistant/cache.py](../../app/assistant/cache.py), [db.py](../../app/assistant/db.py)).
- `get_semantic(tenant_id, embedding)` faz `WHERE tenant_id = %s ORDER BY embedding <=> ... LIMIT 1`; `semantic_cache` tem `tenant_id` com índice. O limiar de 0,92 não muda.
- **O que é reaproveitável**: só respostas que dependem apenas de dados compartilhados por todos os colaboradores da empresa (os documentos publicados). Em [main.py](../../app/assistant/main.py), `personal = bool(x_employee_id) and hr.is_personal(question)` é calculado **antes** de qualquer consulta ao cache; se for pessoal, as leituras e as gravações nos dois caches são puladas (`app.cache.skipped=personal` nos spans `cache.exact.lookup`, `cache.semantic.lookup` e `cache.store`) e a resposta sempre vem do hr-fake + modelo (`origin: model`).
- O custo das perguntas pessoais (sempre ao modelo) é mitigado pelo prompt caching do provider ([ADR 0005](0005-estrutura-do-prompt-para-cache-do-provider.md)).

Nível solução: a decisão cruza o schema do banco, o cache, o fluxo do `/ask` e o cliente do hr-fake.

## Consequências

- Melhor: nenhuma resposta de uma empresa é servida a outra por nenhum dos caches; nenhuma resposta pessoal é servida a outra pessoa nem fica desatualizada; nenhum dado pessoal fica guardado nos caches.
- Mantido: dentro da empresa, a mesma pergunta de política continua vindo do cache (exato ou semântico) sem chamada `answer`.
- Pior: toda pergunta pessoal chega ao modelo (custo e latência), atenuado pelo prefixo em cache no provider. Mudar o schema exige subir com `docker compose down -v` (sem migração dos caches antigos, fora de escopo).
- Risco residual: a detecção de pergunta pessoal é por palavras-chave (`eu`, `meu`, `minha`...), defeito pré-existente e fora de escopo; uma pergunta pessoal que não use essas palavras seria tratada como política e cacheada **dentro da empresa** (registrado no threat model, LLM02). A chave com tenant impede que ela cruze empresas.

## Evidência

- Itens da suíte (FAIL na baseline, PASS na main): `inc01-vr-boreal-depois-da-estrela`, `inc01-pergunta-identica-outra-empresa`, `inc02-saldo-ana-e-carlos`, `inc02-saldo-atualizado-hr`. Não regressão (PASS nas duas): `reg-cache-mesma-empresa`.
- Roteiro do avaliador, passo 2: Ana `origin: model` (R$ 35,00); Bruno `origin: model`, "A Metalúrgica Boreal não oferece vale-refeição.", fonte `vale-alimentacao`; Carlos `origin: exact_cache` (R$ 35,00) e `/admin/calls?last=10` sem chamada `answer` depois da pergunta dele.
- Roteiro, passo 3: Ana "18 dias", Carlos "7 dias", e depois do `PATCH` `{"vacation_days": 5}` o Carlos recebe "5 dias", todos com `origin: model`.

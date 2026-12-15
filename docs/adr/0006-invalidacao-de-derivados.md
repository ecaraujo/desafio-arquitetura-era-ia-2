# 0006. Reindexar como reconciliação e invalidar as respostas da empresa quando a base dela muda

- Status: aceita
- Data: 2026-12-14
- Nível: solução

## Contexto

[INC-03](../incidents/INC-03.md): o RH da Estrela removeu o `auxilio-academia`; a remoção respondeu 200 e o documento sumiu da lista, mas o assistente continuou oferecendo R$ 80,00 e citando o documento, até para perguntas com palavras novas. Duas causas, as duas sobre **estado derivado**:

1. `knowledge.reindex()` percorria só os documentos que existem em `documents`. Os trechos de um documento removido nunca eram visitados e ficavam órfãos em `chunks` (2 trechos de `auxilio-academia` depois do `DELETE`), e a busca continuava a encontrá-los: pergunta nova → `origin: model` citando o documento removido.
2. Nem publicar nem remover tocava nos caches de resposta. A pergunta já feita continuava vindo de `answer_cache`/`semantic_cache`; o mesmo valia para a versão alterada do `home-office` (R$ 150,00 → R$ 200,00: a pergunta repetida seguia com R$ 150,00, `origin: exact_cache`).

Restrições: os caches continuam existindo ([ADR 0004](0004-chave-e-politica-do-cache.md)); a remoção e a alteração precisam valer tanto para perguntas novas quanto para as já feitas; o contrato das rotas de documentos é mantido.

## Opções consideradas

Para o índice:

1. **Reindexação como reconciliação** do índice da empresa com o conjunto atual de documentos (apaga órfãos, troca trechos de documentos alterados, deixa os iguais), numa transação.
2. **Apagar os trechos só na rota `DELETE`**: corrige a remoção pela rota, mas o índice continua podendo divergir dos documentos por qualquer outro caminho (falha no meio de uma publicação, carga inicial). Reconciliar é idempotente e cobre todos.

Para as respostas guardadas:

3. **Invalidar os dois caches da empresa** quando a reconciliação muda alguma coisa.
4. **Versão da base da empresa na chave** (contador/hash entra na chave dos dois caches): invalida sem `DELETE`, mas cada `/ask` precisa ler a versão, e as entradas antigas ficam como lixo. Opção válida, preterida pela simplicidade.
5. **Invalidação fina por documento citado**: respostas "não encontrei" e respostas cujo trecho só foi recuperado (sem ser citado) também dependem da base e ficariam erradas; mais complexa, sem ganho no volume atual.
6. **TTL nos caches**: a resposta revogada continuaria sendo servida até expirar (o relato fala em 14 pedidos de reembolso indevidos).

## Decisão

Opções 1 e 3.

- [knowledge.reindex()](../../app/assistant/knowledge.py) reconcilia: calcula os embeddings dos documentos novos/alterados **fora** da transação e, numa transação só, apaga os trechos de `doc_id` que não existem mais em `documents` e troca os trechos de cada documento alterado. Documentos com o mesmo hash ficam como estão (`unchanged`). O resumo devolvido pelas rotas ganha `removed` (campo adicional; o contrato é mantido).
- `knowledge.sync(tenant_id)` = `reindex` + `invalidate_answers` quando `indexed` ou `removed` não estão vazios. `cache.invalidate_tenant()` apaga, numa transação, as linhas da empresa em `answer_cache` e `semantic_cache` (coluna `tenant_id`, ADR 0004). O resumo traz `cache_invalidated` com as contagens (`null` quando nada mudou).
- Ordem nas rotas ([main.py](../../app/assistant/main.py), `publish_document` e `revoke_document`): `upsert`/`delete` do documento → reconciliação → invalidação → resposta. Publicar um documento idêntico não invalida nada. Spans `documents.publish`/`documents.delete` com `app.reindex.indexed`, `app.reindex.removed`, `app.cache.invalidated` e as contagens.
- A invalidação é **por empresa**: uma publicação na Boreal não apaga as respostas da Estrela.
- Com a política de conteúdo do [ADR 0007](0007-defesa-contra-conteudo-hostil.md), um documento recusado (422) não muda a base e não invalida nada.

Nível solução: cruza a base de documentos, o índice vetorial, os dois caches e as rotas.

## Consequências

- Melhor: o índice é sempre igual ao que os documentos atuais geram (inclusive depois de remoções) e reindexar sem mudança não faz nada; perguntas novas e repetidas passam a refletir a base atual logo depois da publicação ou da remoção.
- Pior: toda publicação que muda a base esvazia os caches de resposta da empresa; as próximas perguntas pagam o modelo de novo (custo pontual; publicações são raras perto das perguntas, e o prefixo em cache do provider, [ADR 0005](0005-estrutura-do-prompt-para-cache-do-provider.md), barateia essas chamadas).
- Risco residual: se a reconciliação falhar no meio (provider fora no cálculo de embeddings), a rota responde 5xx e o documento fica gravado sem índice novo; a próxima publicação ou remoção da empresa reconcilia de novo. Os caches só são invalidados depois da reconciliação.

## Evidência

- Itens da suíte (FAIL na baseline, PASS na main): `inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova`, `inc03-documento-alterado`.
- Roteiro do avaliador, passo 4: `DELETE auxilio-academia` → `{"removed":["auxilio-academia"],"cache_invalidated":{"exact":1,"semantic":1}}`; Carlos "Qual o valor do auxílio academia?" e Ana "Como funciona o auxílio academia da empresa?" → "Não encontrei essa informação nos documentos da sua empresa.", sem fonte, `origin: model`; home office: Bruno R$ 150,00 → publicação → Daniela R$ 200,00, `origin: model`.
- Banco: `docker compose exec postgres psql -U vereda -d vereda -c "SELECT tenant_id, doc_id, count(*) FROM chunks GROUP BY 1,2"` sem `auxilio-academia` depois do `DELETE`.
- Idempotência: publicar de novo o mesmo `home-office` → `{"indexed":[],"removed":[],"cache_invalidated":null}`.
- Invalidação restrita à empresa: Ana pergunta o vale-refeição, o RH da Boreal publica `refeitorio-horario` (`cache_invalidated` só da Boreal), e o Carlos recebe o vale-refeição com `origin: exact_cache`.

## Context

- `reindex(tenant_id)` lê `documents` e o par `(doc_id, doc_hash)` de `chunks`. Para cada documento com hash diferente, apaga os trechos daquele `doc_id` e insere os novos. Documentos ausentes de `documents` **nunca** são visitados.
- `publish_document` e `revoke_document` chamam `reindex` e não tocam nos caches.
- Depois da mudança `answer-cache-isolation`, as duas tabelas de cache têm `tenant_id`.

## Goals / Non-Goals

**Goals:**
- Depois de remover um documento, nenhuma resposta o cita nem repete o seu conteúdo, seja a pergunta nova ou repetida.
- Depois de publicar uma versão alterada, as respostas usam a versão nova, inclusive para perguntas já feitas.
- Reindexar duas vezes seguidas não muda nada (idempotência).

**Non-Goals:**
- Migrar o conteúdo antigo dos caches (o avaliador sobe com `down -v`).
- Invalidação fina por documento (quais respostas citaram qual documento).

## Decisions

### D1. Reindexação como reconciliação
Numa transação por empresa:
1. `DELETE FROM chunks WHERE tenant_id = %s AND doc_id NOT IN (SELECT doc_id FROM documents WHERE tenant_id = %s)` → órfãos removidos (lista devolvida em `summary["removed"]`).
2. Para cada documento novo ou com hash diferente: apagar os trechos do `doc_id` e inserir os novos (como hoje), na mesma transação, para não haver janela com trechos duplicados.
3. Documentos com hash igual: `unchanged`.
Os embeddings são calculados **antes** de abrir a transação (a chamada ao provider não fica dentro dela).

### D2. Invalidação dos derivados por empresa
`knowledge.invalidate_answers(tenant_id)`: `DELETE FROM answer_cache WHERE tenant_id = %s` e `DELETE FROM semantic_cache WHERE tenant_id = %s`. Chamada sempre que a reconciliação muda alguma coisa (`indexed` ou `removed` não vazios), o que cobre publicar versão nova e remover. Publicar um documento idêntico não invalida.
*Alternativas consideradas:*
- **versão da base na chave** (um contador/hash da base da empresa entra na chave dos dois caches): invalida implicitamente, sem DELETE, mas deixa lixo e exige ler a versão a cada `/ask`. Fica registrada no ADR como opção válida;
- **invalidação fina por documento citado**: respostas "não encontrei" e respostas cujo trecho foi apenas recuperado (e não citado) ficariam erradas; mais complexa sem ganho no volume atual;
- **TTL**: a resposta revogada continuaria sendo servida até expirar (14 pedidos de reembolso indevidos no relato).

### D3. Ordem nas rotas
`upsert/delete` do documento → `reindex` (reconciliação) → `invalidate_answers` se houve mudança → resposta. Se o reindex falhar (provider fora), a rota responde 5xx e os caches **não** são preservados com conteúdo velho: invalidar antes de reindexar também é aceitável. O ADR registra a ordem escolhida.

### D4. Interação com o INC-05
A política de conteúdo da mudança 7 roda **antes** do upsert. Documento recusado (422) não muda a base e não invalida nada.

## Risks / Trade-offs

- [Toda publicação esvazia o cache da empresa (custo pontual)] → publicações são raras em relação às perguntas; a invalidação é por empresa, a outra não é afetada.
- [Seed na subida] → `seed()` chama `reindex` com os caches vazios; a invalidação ali não tem efeito.

## Open Questions

- Nenhuma.

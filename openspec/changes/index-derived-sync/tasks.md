## 1. Reconciliação do índice

- [ ] 1.1 `knowledge.reindex()`: remover os trechos órfãos (design D1, passo 1) e devolver `summary["removed"]`
- [ ] 1.2 Calcular os embeddings fora da transação; apagar e inserir os trechos de cada documento alterado numa transação só
- [ ] 1.3 Conferir a idempotência: chamar a reindexação duas vezes (via publicação de documento idêntico) → tudo `unchanged`, `removed` vazio

## 2. Invalidação dos derivados

- [ ] 2.1 `cache.py`/`knowledge.py`: `invalidate_answers(tenant_id)` apagando `answer_cache` e `semantic_cache` da empresa
- [ ] 2.2 `main.py`: em `publish_document` e `revoke_document`, chamar `invalidate_answers` quando `indexed` ou `removed` não estiverem vazios (design D3); registrar no span da rota `app.cache.invalidated` e as contagens

## 3. Verificação

- [ ] 3.1 Ambiente limpo; roteiro do avaliador passo 4 inteiro (academia antes/depois, pergunta nova, home office 150 → 200)
- [ ] 3.2 Consulta ao banco: `docker compose exec postgres psql -U vereda -d vereda -c "SELECT doc_id, count(*) FROM chunks WHERE tenant_id='estrela' GROUP BY 1"` sem `auxilio-academia` após o DELETE
- [ ] 3.3 Cenário "invalidação restrita à empresa" (spec) à mão: pergunta da Estrela no cache, publicação na Boreal, a Estrela continua `exact_cache`
- [ ] 3.4 `python evals/gate.py` em ambiente limpo: os itens `inc03-*` passam; a suíte inteira continua passando, exceto INC-05
- [ ] 3.5 Escrever `docs/adr/0006-invalidacao-de-derivados.md` (Nível: solução; cita INC-03; opções do design D2; evidência: `inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova`, `inc03-documento-alterado`)
- [ ] 3.6 Completar `docs/incidents/INC-03.md` (ADR + ids); commit e push

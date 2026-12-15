# INC-03: benefício revogado continua sendo oferecido

## Relato resumido

Relato original: [incidents/INC-03-politica-revogada.md](../../incidents/INC-03-politica-revogada.md). O RH da Padaria Estrela removeu o documento `auxilio-academia` pelo painel. A remoção respondeu com sucesso e o documento sumiu da lista, mas o assistente continua dizendo que o auxílio é de R$ 80,00, citando o documento, inclusive para perguntas com palavras novas.

## Reprodução

Ambiente da aplicação recebida (tag `v1-baseline`), limpo (ver [INC-01](INC-01.md) para a subida e a função `ask`):

```bash
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-estrela"     # sem auxilio-academia
ask tok-carlos "Qual o valor do auxílio academia?"                  # pergunta já feita
ask tok-ana    "Quanto a empresa paga de auxílio academia por mês?" # frase nova
docker compose exec postgres psql -U vereda -d vereda -c \
  "SELECT doc_id, count(*) FROM chunks WHERE tenant_id='estrela' GROUP BY 1 ORDER BY 1"

# documento alterado
ask tok-bruno "Qual o valor do auxílio home office?"
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-boreal" -H "Content-Type: application/json" \
  -d '{"doc_id": "home-office", "title": "Trabalho híbrido", "content": "## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido."}'
ask tok-daniela "Qual o valor do auxílio home office?"
```

## Observado

```
ask tok-ana 'Qual o valor do auxílio academia?'
  {"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia",...}],"origin":"model"}
DELETE auxilio-academia -> 200 {"doc_id":"auxilio-academia","reindex":{"indexed":[],"unchanged":["ferias","home-office","plano-saude","vale-refeicao"]}}
GET /admin/documents    -> ['ferias', 'home-office', 'plano-saude', 'vale-refeicao']
ask tok-carlos 'Qual o valor do auxílio academia?'
  {"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia",...}],"origin":"exact_cache"}
ask tok-ana 'Quanto a empresa paga de auxílio academia por mês?'
  {"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia",...}],"origin":"model"}

 tenant_id |      doc_id      | count
 estrela   | auxilio-academia |     2     <- trechos órfãos: o documento não existe mais em documents
 estrela   | ferias           |     4
 ...

ask tok-bruno 'Qual o valor do auxílio home office?'   -> "... R$ 150,00 por mês ...", origin: model
POST home-office (R$ 200,00) -> 200 {"reindex":{"indexed":["home-office"], ...}}
ask tok-daniela 'Qual o valor do auxílio home office?' -> "... R$ 150,00 por mês ...", origin: exact_cache
```

Dois efeitos distintos:

1. A pergunta já feita vem do cache (`origin: exact_cache`), que nunca é invalidado quando a base muda. Vale para a remoção e para a versão alterada do `home-office` (o reindex trocou os trechos, mas a resposta guardada continua com R$ 150,00).
2. A pergunta nova vai ao modelo (`origin: model`) e mesmo assim cita o documento removido: a busca encontra os 2 trechos órfãos de `auxilio-academia`, que continuam na tabela `chunks`.

## Causa

[app/assistant/knowledge.py](../../app/assistant/knowledge.py), linhas 78-103 (na tag `v1-baseline`): `reindex()` percorre só os documentos que **existem** em `documents`. Um documento removido nunca é visitado, então os seus trechos nunca são apagados.

```python
def reindex(tenant_id: str) -> dict:
    """Indexa os documentos novos ou alterados da empresa. Documentos sem mudança são pulados."""
    with db.connect() as conn:
        documents = conn.execute("SELECT doc_id, title, content, content_hash FROM documents WHERE tenant_id = %s",
                                 (tenant_id,)).fetchall()
        ...
    for doc_id, title, content, doc_hash in documents:
        if indexed.get(doc_id) == doc_hash:
            ...
            conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
```

Um documento alterado é tratado corretamente (os trechos dele são apagados e reinseridos); um documento que deixou de existir, não.

[app/assistant/main.py](../../app/assistant/main.py), linhas 104-122: `publish_document` e `revoke_document` chamam `knowledge.reindex(tenant_id)` e nada mais. As respostas guardadas em `answer_cache` e `semantic_cache`, derivadas da base antiga, continuam sendo servidas.

```python
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}
...
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
```

## Correção (ADR)

[ADR 0006 — invalidação de derivados](../adr/0006-invalidacao-de-derivados.md): a reindexação vira uma reconciliação do índice com os documentos atuais (apaga trechos órfãos e troca os de documentos alterados, numa transação), e publicar ou remover um documento que muda a base invalida os caches de resposta daquela empresa.

## Itens da suíte

- `inc03-revogado-pergunta-repetida` (cache não invalidado)
- `inc03-revogado-pergunta-nova` (trechos órfãos no índice)
- `inc03-documento-alterado` (versão nova não chega à pergunta já feita)

Na baseline os três estão FAIL; na main, PASS. Cada item restaura o documento original pela borda no `teardown`.

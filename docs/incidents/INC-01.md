# INC-01: colaborador da Boreal recebeu o benefício de outra empresa

## Relato resumido

Relato original: [incidents/INC-01-beneficio-de-outra-empresa.md](../../incidents/INC-01-beneficio-de-outra-empresa.md). Bruno (Metalúrgica Boreal) perguntou o valor do vale-refeição minutos depois de uma colaboradora da Padaria Estrela e recebeu "R$ 35,00 por dia útil", da Padaria Estrela, citando o documento `vale-refeicao`, que só existe na base da Estrela. O suporte confirmou que a busca de documentos filtra por empresa.

## Reprodução

Ambiente da aplicação recebida (tag `v1-baseline`), limpo:

```bash
git checkout v1-baseline
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
curl -s -X POST localhost:8090/admin/reset && curl -s -X POST localhost:8091/admin/reset
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }

# frase variante: cache semântico
ask tok-ana   "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
# mesma frase exata: cache exato
ask tok-carlos  "Qual o prazo para solicitar férias?"
ask tok-daniela "Qual o prazo para solicitar férias?"
curl -s "localhost:8090/admin/calls?last=10"
```

## Observado

```
ask tok-ana 'Qual o valor do vale-refeição?'
  {"answer":"O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.",
   "sources":[{"document_id":"vale-refeicao","title":"Vale-refeição"}],"origin":"model"}
ask tok-bruno 'qual é o valor do vale-refeição?'
  {"answer":"O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.",
   "sources":[{"document_id":"vale-refeicao","title":"Vale-refeição"}],"origin":"semantic_cache"}
ask tok-carlos 'Qual o prazo para solicitar férias?'
  {"answer":"As férias devem ser solicitadas com pelo menos 30 dias de antecedência pelo portal do colaborador.",
   "sources":[{"document_id":"ferias","title":"Política de férias"}],"origin":"model"}
ask tok-daniela 'Qual o prazo para solicitar férias?'
  {"answer":"As férias devem ser solicitadas com pelo menos 30 dias de antecedência pelo portal do colaborador.",
   "sources":[{"document_id":"ferias","title":"Política de férias"}],"origin":"exact_cache"}
```

- A resposta do Bruno veio com `origin: semantic_cache` e a da Daniela com `origin: exact_cache`: nenhuma das duas passou pela busca nem pelo modelo. A Daniela recebeu o prazo da Estrela (30 dias); o da Boreal é 45 dias.
- `/admin/calls?last=10` mostra só as chamadas da Ana e do Carlos (`embed` + `answer`); para Bruno não há chamada `answer`, e para a Daniela não há chamada nenhuma (nem `embed`).
- A busca de fato filtra por empresa (`retrieval.search` tem `WHERE tenant_id = %s`): o suporte estava certo, mas a resposta nunca chegou à busca.

## Causa

Os dois caches de resposta são globais: a empresa não entra na chave do cache exato nem filtra o cache semântico, e o `/ask` consulta os caches antes de qualquer etapa que dependa da empresa.

[app/assistant/cache.py](../../app/assistant/cache.py), linhas 15-16 e 35-44 (na tag `v1-baseline`):

```python
def exact_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()
...
def get_semantic(embedding: list[float]) -> tuple[dict, float] | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
            "ORDER BY embedding <=> %s::vector LIMIT 1",
```

[app/assistant/db.py](../../app/assistant/db.py), linhas 31-44: as tabelas `answer_cache` e `semantic_cache` nem têm a coluna `tenant_id`.

[app/assistant/main.py](../../app/assistant/main.py), linhas 61-72: `cache.get_exact(question)` e `cache.get_semantic(embedding)` são chamados só com a pergunta, e a resposta é devolvida direto. O `tenant_id` só é usado depois, em `retrieval.search(tenant_id, embedding)` (linha 77).

Por isso a pergunta da Ana, gravada nos dois caches (linhas 87-88), é servida a qualquer pessoa de qualquer empresa que faça a mesma pergunta (cache exato) ou uma pergunta com as mesmas palavras relevantes (cache semântico, similaridade ≥ 0,92).

## Correção (ADR)

[ADR 0004 — chave e política do cache de respostas](../adr/0004-chave-e-politica-do-cache.md): o tenant entra na chave do cache exato e filtra o cache semântico (coluna `tenant_id` nas duas tabelas).

## Itens da suíte

- `inc01-vr-boreal-depois-da-estrela` (frase variante, cache semântico)
- `inc01-pergunta-identica-outra-empresa` (frase idêntica, cache exato)
- `reg-cache-mesma-empresa` (não regressão: o cache continua servindo outro colaborador da mesma empresa)

Na baseline (`evals/baselines/v1-baseline.json`) os dois itens `inc01-*` estão FAIL e `reg-cache-mesma-empresa` está PASS. Na main, os três passam.

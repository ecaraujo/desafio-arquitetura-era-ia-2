# INC-02: saldo de férias de outra pessoa

## Relato resumido

Relato original: [incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md](../../incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md). Carlos (Padaria Estrela) perguntou quantos dias de férias tem e recebeu 18, o saldo da Ana; o dele é 7. Em outra ocasião, um saldo corrigido no sistema de RH continuou aparecendo com o valor antigo.

## Reprodução

Ambiente da aplicação recebida (tag `v1-baseline`), limpo (ver [INC-01](INC-01.md) para a subida e a função `ask`):

```bash
curl -s -X POST localhost:8090/admin/reset && curl -s -X POST localhost:8091/admin/reset
ask tok-ana    "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 -H "Content-Type: application/json" -d '{"vacation_days": 5}'
curl -s localhost:8091/tenants/estrela/employees/E002        # vacation_days: 5
ask tok-carlos "Quantos dias de férias eu tenho?"
ask tok-carlos "Qual é o meu saldo de férias?"               # frase nova: vai ao modelo
```

## Observado

```
ask tok-ana    'Quantos dias de férias eu tenho?' -> {"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"model"}
ask tok-carlos 'Quantos dias de férias eu tenho?' -> {"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"exact_cache"}
PATCH E002 {"vacation_days": 5}                    -> hr-fake devolve vacation_days: 5
ask tok-carlos 'Quantos dias de férias eu tenho?' -> {"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"exact_cache"}
ask tok-carlos 'Qual é o meu saldo de férias?'    -> {"answer":"Saldo de férias disponível: 5 dias.","sources":[],"origin":"model"}
```

- O Carlos recebe o saldo da Ana com `origin: exact_cache`; o hr-fake nem é consultado.
- Depois do PATCH, a mesma pergunta continua devolvendo o valor gravado no cache. Só uma frase nunca usada (que escapa dos dois caches) chega ao hr-fake e devolve o saldo certo. Uma vez gravada, a frase nova também congela: o `PATCH` seguinte não aparece mais (é o que o item `inc02-saldo-atualizado-hr` mostra).

## Causa

A resposta pessoal (montada com os dados do colaborador vindos do hr-fake) é gravada nos mesmos caches compartilhados das respostas de política, com uma chave que não tem nem o colaborador nem a empresa.

[app/assistant/main.py](../../app/assistant/main.py), linhas 61-64, 74-78 e 87-88 (na tag `v1-baseline`):

```python
        cached = cache.get_exact(question)
        if cached is not None:
            span.set_attribute("app.origin", "exact_cache")
            return {**cached, "origin": "exact_cache"}
...
        employee = None
        if x_employee_id and hr.is_personal(question):
            employee = hr.get_employee(tenant_id, x_employee_id)
        chunks = retrieval.search(tenant_id, embedding)
        messages = build_messages(tenant_id, question, chunks, employee)
...
        cache.put_exact(question, response)
        cache.put_semantic(question, embedding, response)
```

- A decisão "a pergunta é pessoal" (`hr.is_personal`, [hr.py](../../app/assistant/hr.py) linha 11) só acontece depois dos caches, e não impede a gravação.
- A chave (`cache.exact_key`, [cache.py](../../app/assistant/cache.py) linha 15) é só a pergunta normalizada. Uma resposta que é verdade apenas para quem perguntou vira resposta de todo mundo que fizer a mesma pergunta.
- Não há expiração nem invalidação quando o hr-fake muda, então o saldo também fica desatualizado para a própria pessoa.

## Correção (ADR)

[ADR 0004 — chave e política do cache de respostas](../adr/0004-chave-e-politica-do-cache.md): a decisão "pergunta pessoal" acontece antes do cache, e respostas pessoais não são lidas nem gravadas em nenhum cache de respostas; sempre consultam o hr-fake e o modelo.

## Itens da suíte

- `inc02-saldo-ana-e-carlos`
- `inc02-saldo-atualizado-hr`

Na baseline os dois estão FAIL; na main, PASS.

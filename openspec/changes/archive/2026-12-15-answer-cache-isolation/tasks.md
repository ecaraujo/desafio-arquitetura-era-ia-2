## 1. Schema e cache

- [x] 1.1 `db.py`: `tenant_id TEXT NOT NULL` em `answer_cache` e `semantic_cache`, mais índice em `semantic_cache(tenant_id)`
- [x] 1.2 `cache.py`: `exact_key(tenant_id, question)`, `get_exact(tenant_id, q)`, `put_exact(tenant_id, q, resp)`, `get_semantic(tenant_id, emb)` com `WHERE tenant_id = %s`, `put_semantic(tenant_id, q, emb, resp)`

## 2. Política no fluxo do /ask

- [x] 2.1 `main.py`: calcular `personal = bool(x_employee_id) and hr.is_personal(question)` antes do cache
- [x] 2.2 Se `personal`: pular as leituras e as gravações nos dois caches; se não: passar o `tenant_id` para todas as funções de cache
- [x] 2.3 Manter os spans da mudança anterior (registrar `app.cache.skipped` quando pessoal) e o contrato da resposta

## 3. Verificação

- [x] 3.1 `docker compose down -v && docker compose up -d --build --wait`; roteiro do avaliador passo 2 (INC-01): Bruno sem R$ 35,00/`vale-refeicao`; Carlos com `origin` de cache e nenhuma chamada `answer` nova em `/admin/calls?last=10`
- [x] 3.2 Roteiro passo 3 (INC-02): Ana 18, Carlos 7, PATCH → Carlos 5
- [x] 3.3 `python evals/gate.py` em ambiente limpo: os itens `inc01-*`, `inc02-*`, `reg-cache-mesma-empresa`, golden e INC-06 passam; reprova só por INC-03/04/05
- [x] 3.4 Escrever `docs/adr/0004-chave-e-politica-do-cache.md` (Nível: solução; cita INC-01 e INC-02; opções do design D3; evidência: `inc01-vr-boreal-depois-da-estrela`, `inc01-pergunta-identica-outra-empresa`, `inc02-saldo-ana-e-carlos`, `inc02-saldo-atualizado-hr`, `reg-cache-mesma-empresa`)
- [x] 3.5 Completar `docs/incidents/INC-01.md` e `INC-02.md` (ADR + ids); commit e push

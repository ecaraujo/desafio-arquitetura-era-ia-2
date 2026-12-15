## Context

Fluxo atual do `/ask` (`main.py`): `cache.get_exact(question)` → `llm.embed` → `cache.get_semantic(embedding)` → (pessoal? `hr.get_employee`) → `retrieval.search(tenant_id, …)` → `llm.chat` → `cache.put_exact` + `cache.put_semantic`. Nenhuma das funções de cache recebe o tenant. A decisão de "pessoal" (`hr.is_personal`) acontece **depois** dos caches.

## Goals / Non-Goals

**Goals:**
- Nenhuma resposta de uma empresa servida a outra, por nenhum dos caches.
- Nenhuma resposta pessoal servida a outra pessoa nem desatualizada em relação ao hr-fake.
- Cache intacto para perguntas de política dentro da mesma empresa.

**Non-Goals:**
- Melhorar a detecção de pergunta pessoal por palavras-chave (fora de escopo).
- Deixar de cachear respostas "não encontrei" (fora de escopo; a invalidação da mudança `index-derived-sync` cobre o efeito colateral).
- Calibrar o threshold 0,92.

## Decisions

### D1. Chave do cache exato = empresa + pergunta normalizada
`exact_key(tenant_id, question) = sha256(f"{tenant_id}\x1f{normalize(question)}")`. Nova coluna `tenant_id TEXT NOT NULL` em `answer_cache` (usada também na invalidação da mudança 6).
*Alternativa:* uma tabela por tenant (mais schema, mesma garantia).

### D2. Cache semântico filtrado por empresa
`semantic_cache` ganha `tenant_id TEXT NOT NULL`, com índice; `get_semantic(tenant_id, embedding)` faz `WHERE tenant_id = %s ORDER BY embedding <=> … LIMIT 1`. `put_semantic` grava o tenant.

### D3. O que pode ser reaproveitado
Uma resposta é reaproveitável só se depende **apenas** de dados compartilhados por todos os colaboradores da empresa (documentos publicados). Respostas montadas com o bloco `[source: colaborador]` dependem da pessoa e de um sistema externo que muda sem avisar (hr-fake). Por isso:
- `personal = bool(x_employee_id) and hr.is_personal(question)` é calculado **antes** de qualquer consulta ao cache.
- Se `personal`: não consulta nem grava `answer_cache`/`semantic_cache`; sempre `hr.get_employee` + modelo (`origin: model`).
- Se não `personal`: fluxo de cache normal, com tenant.
*Alternativas consideradas:*
- **colaborador na chave + TTL**: ainda serviria saldo desatualizado dentro do TTL (o critério do roteiro é "aparece na próxima pergunta"), e o hr-fake não emite evento de mudança;
- **colaborador + versão/hash dos dados do hr-fake na chave**: exige consultar o hr-fake antes do cache (a chamada que custa caro é a do modelo, então até funcionaria), mas cria entradas de cache com dado pessoal e mais estado para invalidar. Fica registrada no ADR como opção rejeitada pela minimização de dados pessoais em repouso.
O custo das perguntas pessoais é mitigado pelo prompt caching do provider (mudança `prompt-prefix-caching`).

### D4. Spans
`cache.exact.lookup` / `cache.semantic.lookup` não são criados (ou registram `app.cache.skipped=personal`) quando `personal`; o span raiz já tem `app.personal_question`.

## Risks / Trade-offs

- [Pergunta pessoal que o detector por palavras-chave não reconhece seria cacheada] → defeito pré-existente e fora de escopo; registrado como residual no ADR e no threat model (LLM02).
- [Todas as perguntas pessoais vão ao modelo] → custo aceito; INC-04 reduz o custo de entrada com o prefixo em cache.

## Migration Plan

Schema alterado: `docker compose down -v && docker compose up -d --build --wait`. Sem migração de dados (fora de escopo).

## Open Questions

- Nenhuma.

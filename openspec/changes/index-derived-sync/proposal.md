## Why

INC-03: o RH da Estrela revogou o auxílio academia e removeu o documento pelo painel, que respondeu com sucesso e tirou o documento da lista. Mesmo assim, o assistente continuou oferecendo R$ 80,00 e citando o documento, inclusive para perguntas com palavras novas. Duas causas: (1) `knowledge.reindex()` só percorre os documentos que existem, então os trechos de um documento removido ficam órfãos no índice; (2) nada do que foi derivado da base (as respostas nos caches exato e semântico) é invalidado quando ela muda. O mesmo vale para uma versão alterada: perguntas já feitas continuam com a resposta velha (requisito 5).

## What Changes

- A reindexação passa a ser uma reconciliação idempotente: o índice da empresa fica igual ao conjunto atual de documentos. Remove os trechos de documentos que deixaram de existir e substitui os de documentos alterados (sem sobrar trecho velho).
- Toda mudança na base de uma empresa (publicar versão nova, remover) invalida os caches de resposta **daquela empresa** (exato e semântico).
- O resumo da reindexação devolvido pelas rotas inclui os documentos removidos (campo adicional; o contrato é mantido).
- ADR 0006 (invalidação de derivados).

## Capabilities

### New Capabilities
- `knowledge-index`: índice sincronizado com os documentos e invalidação dos derivados quando a base muda.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- `app/assistant/knowledge.py` (`reindex`, nova `invalidate_answers`), `cache.py` (delete por tenant), `main.py` (rotas de publicar/remover).
- Depende da coluna `tenant_id` nos caches (mudança `answer-cache-isolation`).
- Itens que passam a PASS: `inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova`, `inc03-documento-alterado`.

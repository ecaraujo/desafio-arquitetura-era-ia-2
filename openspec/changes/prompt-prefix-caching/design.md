## Context

- `prompt.system_prompt()` = `f"Data e hora atual: {datetime.now(BRT).isoformat()}\n\n{MANUAL}"`.
- O provider serializa cada mensagem como `<|papel|>\n<conteúdo>\n` e compara com as chamadas dos últimos 5 min ao mesmo modelo. Prefixo comum ≥ 1.024 tokens (`ceil(chars/4)`) → os tokens do prefixo, arredondados para baixo em blocos de 128, são cobrados a 10%.
- `MANUAL` tem 5.759 caracteres: `<|system|>\n` + MANUAL ≈ 1.443 tokens, o suficiente para passar de 1.024 sozinho.
- A tarefa exige que a **última** mensagem user comece com `TASK: answer`; as linhas entre `QUESTION:` e `CONTEXT:` são ignoradas pelo modelo.

## Goals / Non-Goals

**Goals:** a 2ª chamada `answer` seguida (dentro de 5 min) tem `cached_tokens >= 1024`; a data e a hora continuam em toda chamada.

**Non-Goals:** reescrever o MANUAL ou "melhorar o prompt"; reduzir a precisão da hora só para caber no cache (truncar para o minuto daria cache só dentro do mesmo minuto, frágil).

## Decisions

### D1. Data e hora depois do bloco fixo
Mensagem system = `MANUAL` + `"\n\nData e hora atual: <isoformat>"` no **final**. O prefixo `<|system|>\n` + MANUAL fica idêntico em toda chamada (≈ 1.443 tokens → 1.408 após o arredondamento em blocos de 128, ≥ 1.024).
*Alternativas:*
- uma segunda mensagem system só com a data (equivalente; um pouco mais explícita na separação);
- a data numa linha entre `QUESTION:` e `CONTEXT:` na mensagem user (o modelo simulado ignora essas linhas; num modelo real funcionaria, mas mistura metadado com a tarefa).
Qualquer uma é aceita pelo critério; o ADR registra a escolhida. Recomendação: D1 (a mais simples, e mantém a "instrução" no system).

### D2. Regra geral, registrada no ADR
"Do mais estável para o mais volátil": nada que varie por chamada, empresa ou colaborador pode entrar antes do fim do bloco fixo. Exemplos do que não pode ir para o início: data, nome da empresa, nome do colaborador, ids de request.

### D3. Prova
Item `inc04-prefixo-cache-provider` (reset do provider, duas perguntas inéditas que chegam ao modelo, `/admin/calls` → a chamada `answer` mais recente com `cached_tokens >= 1024`) e o trace em development mostrando `Data e hora atual` na mensagem system; o span do modelo mostra `gen_ai.usage.cache_read.input_tokens`.

## Risks / Trade-offs

- [Alguém acrescenta algo variável no começo do system no futuro] → o item `inc04-*` reprova no gate; a regra fica escrita no ADR.
- [O MANUAL encolhe abaixo de 1.024 tokens] → o mesmo item reprova; o ADR registra o limite.

## Open Questions

- Nenhuma.

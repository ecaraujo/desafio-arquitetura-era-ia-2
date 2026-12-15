## Why

INC-04: a fatura do provider passou de US$ 1,59 para US$ 5,43 por dia (≈ 3,4×) a partir de 12/08, com o mesmo volume de chamadas e nenhum erro. Em 12/08 (app/CHANGELOG.md), a data e a hora atuais passaram a ser a **primeira linha** do system prompt, com precisão de microssegundos. O prompt caching do provider é por match de prefixo e só vale a partir de 1.024 tokens em comum. Com um valor que muda a cada chamada logo no início, o prefixo comum cai para ~30 caracteres e o bloco fixo de ≈ 1.443 tokens passa a ser cobrado inteiro em toda chamada (e processado de novo, o que deixa tudo "um pouco mais lento"). A feature de 12/08 precisa continuar existindo.

## What Changes

- O prompt passa a ser montado do mais estável para o mais volátil: instruções fixas (`MANUAL`) primeiro, idênticas byte a byte em toda chamada; depois a data e a hora atuais; por último a pergunta e o contexto.
- O modelo continua recebendo a data e a hora em toda chamada.
- ADR 0005 (estrutura do prompt para o cache do provider).

## Capabilities

### New Capabilities
- `prompt-assembly`: ordem estável das mensagens, que preserva o prefixo cacheável e a data/hora em toda chamada.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- `app/assistant/prompt.py` (`system_prompt()` / `build_messages()`).
- Item que passa a PASS: `inc04-prefixo-cache-provider`.
- Benefício colateral: perguntas pessoais (que nunca vão para o cache de respostas) ficam ≈ 10× mais baratas na entrada repetida.

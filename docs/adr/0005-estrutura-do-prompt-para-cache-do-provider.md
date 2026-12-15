# 0005. Montar o prompt do mais estável para o mais volátil: bloco fixo primeiro, data e hora depois

- Status: aceita
- Data: 2026-12-14
- Nível: software

## Contexto

[INC-04](../incidents/INC-04.md): a fatura diária do provider passou de US$ 1,59 para US$ 5,43 (≈ 3,4×) a partir de 12/08, com o mesmo volume de chamadas e nenhum erro. Em 12/08 ([app/CHANGELOG.md](../../app/CHANGELOG.md)) a data e a hora atuais, com microssegundos, viraram a **primeira linha** do system prompt. O cache de prompt do provider é por match de prefixo e só aproveita a partir de 1.024 tokens em comum com uma chamada dos últimos 5 minutos ao mesmo modelo; o que entra no prefixo em cache é cobrado a 10% e não paga a latência de 0,4 ms por token. Com um valor que muda a cada chamada logo no começo, o prefixo comum caiu para ~10 tokens e o bloco fixo (`MANUAL`, 5.759 caracteres; `<|system|>\n` + `MANUAL` = 1.443 tokens) passou a ser cobrado inteiro em toda chamada: `cached_tokens = 0` em `/admin/calls`.

Restrição: a feature de 12/08 continua; o modelo recebe a data e a hora atuais em toda chamada.

## Opções consideradas

1. **Data e hora no fim da mensagem system, depois do `MANUAL`**: o prefixo `<|system|>\n` + `MANUAL` fica idêntico byte a byte em toda chamada.
2. **Uma segunda mensagem system só com a data**: equivalente para o cache, separação um pouco mais explícita.
3. **Data numa linha entre `QUESTION:` e `CONTEXT:` na mensagem user**: o modelo simulado ignora essas linhas; num modelo real funcionaria, mas mistura metadado com a tarefa.
4. **Reduzir a precisão da hora (ex.: minuto)**: o cache só valeria entre chamadas do mesmo minuto, e o prefixo continuaria começando por um valor variável. Frágil.

## Decisão

Opção 1, com a regra geral **"do mais estável para o mais volátil"**: nada que varie por chamada, empresa ou colaborador (data e hora, nome da empresa, nome do colaborador, ids de requisição) entra antes do fim do bloco fixo.

[app/assistant/prompt.py](../../app/assistant/prompt.py): `system_prompt()` devolve `f"{MANUAL}\nData e hora atual: {now}"`. A mensagem user (pergunta, empresa e contexto) vem depois, como antes. O texto do `MANUAL` não mudou.

Conta: o prefixo estável tem 1.443 tokens (`ceil(5.770 / 4)`), que o provider arredonda para 1.408 tokens em cache (11 blocos de 128), acima do mínimo de 1.024. Se o `MANUAL` encolher abaixo de ≈ 4.085 caracteres (1.024 tokens), o cache deixa de valer; o item da suíte reprova.

Nível software: a decisão fica dentro de um componente (a montagem do prompt).

## Consequências

- Melhor: a partir da segunda chamada em 5 minutos, 1.408 dos ≈ 1.650 tokens de entrada são lidos do cache (10% do preço) e não pagam a latência de entrada. O custo por chamada `answer` cai ≈ 3,3×, o que bate com a fatura de antes de 12/08. As perguntas pessoais, que nunca vão para o cache de respostas ([ADR 0004](0004-chave-e-politica-do-cache.md)), são as que mais ganham.
- Mantido: o modelo continua recebendo a data e a hora em toda chamada (no fim do system), conferível no trace em development.
- Passa a ser necessário: qualquer mudança no começo do prompt (inclusive "personalizar" o system por empresa) quebra o cache em silêncio. A regra fica no código (comentário em `system_prompt()`), neste ADR e no item `inc04-prefixo-cache-provider`, que reprova o gate se o prefixo deixar de ser reaproveitado.

## Evidência

- Item da suíte `inc04-prefixo-cache-provider`: FAIL na baseline (`cached_tokens=0 < 1024 na chamada 'answer' mais recente (input_tokens=1640)`), PASS na main.
- Roteiro do avaliador, passo 5 (reset do provider, duas perguntas da Daniela), `/admin/calls?last=10`:

  | | antes (v1) | depois (main) |
  |---|---|---|
  | 1ª chamada `answer` | input 1.645, cached 0, US$ 0,0044625 | input 1.656, cached 0, US$ 0,00449 |
  | 2ª chamada `answer` | input 1.643, cached 0, US$ 0,0045175 | input 1.642, **cached 1.408**, US$ 0,001347 |
  | `/admin/usage` (2 chamadas) | US$ 0,00898 | US$ 0,005837 |

  Em regime (todas as chamadas depois da primeira com o prefixo em cache), o custo por chamada cai de ≈ US$ 0,0045 para ≈ US$ 0,00135 (≈ 3,3×). Numa execução completa da suíte na main: 10 chamadas `answer`, 12.672 tokens lidos do cache de 16.669 de entrada.
- Development (`compose.development.yaml`): no span `chat gpt-fake-large`, a mensagem system termina com `\nData e hora atual: 2026-12-14T22:36:35.809956-03:00` e `gen_ai.usage.cache_read.input_tokens = 1408`.

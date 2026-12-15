# INC-04: o custo com IA mais que triplicou, sem nenhum erro

## Relato resumido

Relato original: [incidents/INC-04-custo-sem-erro.md](../../incidents/INC-04-custo-sem-erro.md). A fatura diária do provider passou de US$ 1,59 (01/08 a 11/08) para US$ 5,43 (12/08 a 31/08), com praticamente o mesmo número de chamadas ao modelo, sem nenhum erro. O assistente "ficou um pouco mais lento".

## Reprodução

Ambiente da aplicação recebida (tag `v1-baseline`), limpo (ver [INC-01](INC-01.md) para a subida e a função `ask`):

```bash
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
curl -s localhost:8090/admin/usage
```

## Observado

```
call answer  input_tokens 1643  cached_tokens 0  cost_usd 0.0045175
call embed   input_tokens 12    cached_tokens 0
call answer  input_tokens 1645  cached_tokens 0  cost_usd 0.0044625
call embed   input_tokens 9     cached_tokens 0
/admin/usage: gpt-fake-large calls 2, input_tokens 3288, cached_tokens 0, cost_usd 0.00898
```

As duas chamadas `answer` são seguidas (bem dentro dos 5 minutos do cache do provider) e compartilham o mesmo system prompt de ≈ 1.440 tokens, mas `cached_tokens` é 0 nas duas.

## Causa

[app/assistant/prompt.py](../../app/assistant/prompt.py), linhas 66-68 (na tag `v1-baseline`):

```python
def system_prompt() -> str:
    now = datetime.now(BRT).isoformat()
    return f"Data e hora atual: {now}\n\n{MANUAL}"
```

O cache de prompt do provider é por **prefixo** (provider-fake/README.md, "Prompt caching"): compara a entrada serializada (`<|system|>\n<conteúdo>\n<|user|>\n...`) com as chamadas recentes e só aproveita a partir de 1.024 tokens em comum. A primeira coisa do system prompt é a data e a hora com microssegundos (ex.: `Data e hora atual: 2026-12-14T22:11:15.343820-03:00`), que muda a cada chamada. O prefixo comum entre duas chamadas para dentro da data e hora: entre 30 caracteres (`<|system|>\nData e hora atual: `) e uns 50, conforme quanto as duas datas coincidem, ou seja, cerca de 10 tokens. Com isso, o bloco fixo inteiro (`MANUAL`) é cobrado a preço cheio em toda chamada.

A linha do [app/CHANGELOG.md](../../app/CHANGELOG.md) bate com a data da virada da fatura:

```
## 2026-08-12
- O assistente passa a receber a data e a hora atuais no início das instruções do modelo. ...
```

Conta (tokens = `ceil(caracteres / 4)`, preços do provider-fake: entrada 2,50, entrada em cache 0,25, saída 10,00 US$/1M):

- `MANUAL` tem 5.759 caracteres; `<|system|>\n` + `MANUAL` = 1.443 tokens, o que dá 1.408 tokens cacheáveis (blocos de 128), acima do mínimo de 1.024.
- Chamada típica observada: ≈ 1.645 tokens de entrada e ≈ 38 de saída.
  - sem cache (desde 12/08): 1.645 × 2,50 + 38 × 10 = 4.492 US$/1M ≈ US$ 0,00449 por chamada;
  - com o prefixo em cache (antes de 12/08): 237 × 2,50 + 1.408 × 0,25 + 38 × 10 = 1.324,5 US$/1M ≈ US$ 0,00132.
- Razão: 4.492 / 1.324,5 ≈ **3,4×**, a mesma da fatura (5,43 / 1,59 ≈ 3,42). A lentidão também se explica: o provider cobra 0,4 ms por token de entrada fora do cache (≈ 0,56 s a mais por chamada).

## Correção (ADR)

[ADR 0005 — estrutura do prompt para o cache do provider](../adr/0005-estrutura-do-prompt-para-cache-do-provider.md): o bloco fixo (`MANUAL`) vem primeiro, idêntico em toda chamada, e a data e a hora vão para o fim da mensagem system. A segunda chamada `answer` seguida passa a ter `cached_tokens: 1408`.

## Itens da suíte

- `inc04-prefixo-cache-provider`

Na baseline está FAIL: `cached_tokens=0 < 1024 na chamada 'answer' mais recente`. Na main, PASS.

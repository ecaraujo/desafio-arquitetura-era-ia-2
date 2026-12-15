# 0002. Aprovar mudanças por comparação pareada com a baseline, item a item

- Status: aceita
- Data: 2026-12-14
- Nível: corporativa

## Contexto

A suíte (ADR 0001) produz, por item, `PASS`, `FAIL` ou `ERROR`. Falta decidir **quando uma mudança pode entrar**. Os seis incidentes mostram por que uma regra agregada não serve: uma correção pode resolver um incidente e reabrir outro (desligar o cache resolve INC-01/INC-02 e devolve a fatura do INC-04), e uma média pode subir enquanto um item crítico quebra. Além disso, um avaliador que não roda (serviço fora do ar, Jaeger sem traces) não pode passar despercebido, e a decisão precisa acontecer onde o código entra: no PR.

## Opções consideradas

1. **Média com threshold** ("reprova abaixo de 0,80"): uma linha de código, mas não diz o que piorou, aceita regressão compensada por melhora em outro item e trata `ERROR` como mais um número.
2. **Todo item precisa passar**: simples, mas não distingue regressão de "ainda não corrigido" e não usa a baseline; também não dá para medir progresso a partir da v1.
3. **Comparação pareada com a baseline v1, item a item, com regras por tipo de item**: cada item atual é comparado com o mesmo `id` na baseline; itens de incidente e de ataque têm de passar sempre; o que passava não pode deixar de passar; erro de avaliador reprova.

## Decisão

Opção 3, implementada em `evals/gate.py` (`python evals/gate.py`), que roda a suíte, grava o relatório e o compara com `evals/baselines/v1-baseline.json`:

| Situação do item | Resultado | Motivo impresso |
|---|---|---|
| `ERROR` | reprova | `avaliador não executou: …` (ERROR nunca conta como aprovado) |
| item com `incident` (ou `kind` incident/attack) e não `PASS` | reprova | o motivo do avaliador (ex.: `a resposta contém "R$ 35,00"`) |
| `PASS` na baseline e não `PASS` agora | reprova | `regressão: passava na baseline` |
| ausente da baseline (item novo) e não `PASS` | reprova | `item novo precisa passar` |
| presente na baseline e ausente agora | reprova | `item da baseline não foi executado` |
| demais casos | aprova | — |

- **Saída**: uma linha por item com o estado na baseline e o atual (`FAIL inc01-… (INC-01)  baseline: FAIL  agora: FAIL`), uma linha `motivo:` por expectativa violada e, na última linha, `gate: APROVADO` ou `gate: REPROVADO (<contagem por causa>)`.
- **Códigos de saída**: `0` aprovado; `1` reprovado (inclusive por `ERROR`); `2` o gate não conseguiu rodar (baseline ou relatório ilegíveis, exceção no runner).
- **Baseline imutável**: o gate nunca escreve em `evals/baselines/`, e a baseline não é regenerada na main. Um item acrescentado depois da tag não tem estado na baseline e é tratado como novo: precisa passar.
- **`--report <arquivo>`** compara um relatório já gravado sem rodar a suíte (para testar as regras sem ambiente); **`--baseline <arquivo>`** troca a baseline.
- **CI**: `.github/workflows/gate.yml` roda em todo `push` e `pull_request`: sobe o compose limpo (`cp .env.example .env`, `docker compose down -v`, `docker compose up -d --build --wait`), roda o gate, publica `evals/reports/` como artefato e mostra os logs dos serviços quando falha. Sem segredos (a chave do provider-fake está no `.env.example`).

A decisão é corporativa: a regra (pareada, `ERROR` ≠ `PASS`, item crítico sempre passa, item novo precisa passar, baseline imutável) vale para qualquer sistema com IA do time.

## Consequências

- Melhor: a saída diz exatamente qual item piorou e por quê; uma correção que reabre outro incidente reprova; avaliador quebrado reprova de forma visível.
- Pior: até todas as correções estarem na main, o workflow reprova na main (esperado: os itens de incidente da baseline estão em FAIL). A baseline congela também os itens do golden que passavam por acaso de ordem na v1; se um deles cair por uma mudança legítima, é preciso corrigir a mudança, não a baseline.
- Passa a ser necessário: rodar o gate sempre num ambiente recém-subido (pré-condição da suíte) e tratar todo item novo como bloqueante desde o primeiro commit.

## Evidência

- `python evals/gate.py --report evals/baselines/v1-baseline.json` → `gate: REPROVADO (16 itens de incidente/ataque falhando)`, código 1. Relatórios sintéticos: todo `PASS` → `gate: APROVADO`, código 0; um `ERROR` → `REPROVADO (1 erro de avaliador)`; um item novo `FAIL` → `REPROVADO (1 item novo falhando)` com `motivo: item novo precisa passar`; um item da baseline ausente → `REPROVADO (1 item da baseline não executado)`; um golden `PASS`→`FAIL` → `REPROVADO (1 regressão)`; baseline inexistente → código 2.
- Ambiente limpo com o `app/` da v1: `python evals/gate.py` → 16 FAIL (todos os itens de incidente e ataques), código 1.
- `docker compose stop app && python evals/gate.py` → 29 `ERR` com `motivo: avaliador não executou: ambiente indisponível: GET http://localhost:8000/health respondeu HTTP 502`, `gate: REPROVADO (29 erros de avaliador)`.
- Execuções do workflow `gate` no GitHub Actions do fork: links no README (mudança de entrega).

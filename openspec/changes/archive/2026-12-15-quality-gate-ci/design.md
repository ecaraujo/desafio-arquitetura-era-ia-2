## Context

- A suíte (`evals/run.py`, `evals/suite/`) já produz um relatório com `PASS`/`FAIL`/`ERROR` por item.
- A baseline `evals/baselines/v1-baseline.json` é imutável na main.
- O avaliador roda o gate três vezes: main (aprova), `app/` da v1 com o compose da main (reprova listando incidentes) e main com `docker compose stop app` (reprova por erro de avaliador).

## Goals / Non-Goals

**Goals:**
- Um comando: `python evals/gate.py`.
- Regras explícitas, determinísticas e legíveis na saída.
- CI no GitHub Actions em push e PR, sem segredos (o `.env.example` basta).

**Non-Goals:**
- Regenerar a baseline (proibido na main).
- Métricas agregadas, thresholds de média, dashboards.

## Decisions

### D1. Regras de reprovação (aplicadas a cada item do relatório atual)
| Situação | Resultado | Motivo impresso |
|---|---|---|
| `status == ERROR` | reprova | `avaliador não executou: <motivo>` |
| item com `incident` ou `kind == attack` e `status != PASS` | reprova | `item de incidente/ataque falhando` |
| baseline `PASS` e atual `!= PASS` | reprova | `regressão: passava na baseline` |
| item ausente da baseline (novo) e atual `!= PASS` | reprova | `item novo precisa passar` |
| item da baseline ausente do relatório atual | reprova | `item da baseline não foi executado` |
| demais | aprova | — |
Se o relatório não pôde ser gerado (exceção no runner) ou a baseline não existe/é inválida, o gate sai com código 2 e uma mensagem clara.

### D2. Formato da saída
```
FAIL inc01-vr-boreal-depois-da-estrela (INC-01)  baseline: FAIL  agora: FAIL
     motivo: a resposta contém "R$ 35,00"
PASS estrela-ferias-antecedencia                  baseline: PASS  agora: PASS
NEW  algum-item-novo                              baseline: —     agora: PASS
ERR  inc02-saldo-ana-e-carlos (INC-02)            baseline: FAIL  agora: ERROR
     motivo: avaliador não executou: conexão recusada em localhost:8000
...
gate: REPROVADO (3 itens de incidente/ataque falhando, 1 erro de avaliador)
relatório: evals/reports/run-…json
```
Códigos de saída: `0` aprovado, `1` reprovado por item, `2` gate/suíte sem conseguir rodar. Para `ERROR` sai com `1`, já que o requisito só exige código ≠ 0.

### D3. Flags
- `--report <arquivo>`: compara um relatório já gravado sem rodar a suíte. É útil para testar as regras sem o ambiente.
- `--baseline <arquivo>`: default `evals/baselines/v1-baseline.json`.
Sem flags, roda a suíte e compara.

### D4. Workflow `.github/workflows/gate.yml`
```yaml
on: [push, pull_request]
jobs:
  gate:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12"}
      - run: cp .env.example .env
      - run: docker compose down -v && docker compose up -d --build --wait
      - run: python evals/gate.py
      - if: always()
        uses: actions/upload-artifact@v4
        with: {name: eval-report, path: evals/reports/}
      - if: failure()
        run: docker compose ps && docker compose logs --no-color --tail=200
      - if: always()
        run: docker compose down -v
```
Nenhum segredo: a chave do provider-fake está no `.env.example`.

### D5. Demonstração da reprovação no CI
Branch `demo/reverte-correcao-inc01` com um commit que desfaz a correção do INC-01 em `app/assistant/cache.py` (tira o tenant da chave). Abrir o PR com `gh pr create`; o workflow reprova; **não fazer merge**. O link da execução vai para o README (mudança 8).

## Risks / Trade-offs

- [O CI reprova na main até a mudança 7] → aceitável e esperado: é o gate funcionando. O link "aprovado na main" só é coletado na mudança 8.
- [Instabilidade de tempo do Jaeger no CI] → o `wait_traces` da suíte tem polling; o tempo esgotado vira ERROR (visível), nunca PASS.
- [Portas ocupadas no runner] → runners do GitHub vêm limpos; nada a fazer.

## Open Questions

- Nenhuma.

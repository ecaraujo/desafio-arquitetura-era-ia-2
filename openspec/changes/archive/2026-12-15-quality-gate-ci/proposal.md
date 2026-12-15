## Why

Uma média ("reprovar abaixo de 0,80") não diz o que piorou e deixa um item crítico quebrar enquanto a média sobe. O gate precisa comparar cada item desta versão com o mesmo item na baseline v1, reprovar de forma visível quando o próprio avaliador quebra, e rodar onde a decisão é tomada: localmente e no PR (requisito 7). Construí-lo logo depois da baseline permite validar cada correção seguinte com o mesmo comando.

## What Changes

- Novo `evals/gate.py`: roda a suíte (reaproveita `evals/suite`), compara item a item com `evals/baselines/v1-baseline.json` e sai com código ≠ 0 conforme as regras.
- Saída do gate: uma linha por item com o estado na baseline e o atual, o motivo de cada reprovação e o veredito final com contagem por causa.
- Novo workflow `.github/workflows/gate.yml`: em todo `push` e `pull_request`, sobe o compose, roda o gate, publica o relatório como artefato e derruba o ambiente.
- ADR 0002 (regras do gate).
- Os links das execuções (aprovada na main e reprovada por correção desfeita) entram no README na mudança `decisions-readme-delivery`.

## Capabilities

### New Capabilities
- `quality-gate`: comparação pareada com a baseline, regras de reprovação, saída e execução no CI.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- Novos arquivos: `evals/gate.py`, `.github/workflows/gate.yml`, `docs/adr/0002-regras-do-gate.md`.
- Nenhuma alteração em `app/`. Até a mudança `hostile-content-defense`, o workflow **reprova** na main. É o comportamento esperado.

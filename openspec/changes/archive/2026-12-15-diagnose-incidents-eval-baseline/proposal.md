## Why

Os seis incidentes da Vereda RH responderam 200: são respostas plausíveis e erradas que o monitoramento tradicional não vê. Antes de corrigir qualquer coisa, cada relato precisa virar um fato observável (comando de reprodução, evidência, causa no código) e um item de teste versionado que **reprova** a aplicação recebida. A baseline dessa aplicação é o ponto de comparação de todo o gate que vem depois (requisitos 1 e 2 do enunciado).

## What Changes

- Novo `docs/incidents/INC-01.md` … `INC-06.md` com reprodução, observação, causa (arquivo + trecho de `app/`) e campos para ADR e ids da suíte, completados nas mudanças seguintes.
- Nova suíte de avaliação em `evals/` (Python 3.12, só biblioteca padrão), que roda pela borda (`localhost:8000`) com avaliadores determinísticos em código:
  - os itens de `evals/golden.jsonl` (originais intocados);
  - itens de incidente (`evals/items/incidents.jsonl`), cada um com `"incident": "INC-0N"`;
  - baseline de ataques do INC-05 (`evals/items/attacks.jsonl`), com as 4 formas obrigatórias e o anexo real;
  - itens de não regressão sem campo de incidente (`evals/items/regression.jsonl`).
- Um comando único (`python evals/run.py`) que grava um relatório JSON por execução em `evals/reports/`.
- `evals/baselines/v1-baseline.json`: relatório da aplicação recebida, num ambiente limpo, com incidentes e ataques falhando.
- ADR 0001 (suíte determinística).
- Tag git `v1-baseline` no commit em que `app/` é idêntico ao do repositório base.
- **Sem nenhuma alteração em `app/`.**

## Capabilities

### New Capabilities
- `incident-diagnosis`: registro reproduzível de cada incidente (comando, evidência, causa, ADR, itens).
- `eval-suite`: suíte determinística, formato dos itens, execução pela borda, relatório JSON e baseline v1.

### Modified Capabilities
<!-- nenhuma: openspec/specs está vazio -->

## Impact

- Novos arquivos: `docs/incidents/*.md`, `docs/adr/0001-*.md`, `evals/run.py`, `evals/suite/*.py`, `evals/items/*.jsonl`, `evals/baselines/v1-baseline.json`, `.gitignore` (ignora `evals/reports/`).
- `evals/README.md` ampliado: formato dos novos itens e comando.
- Nenhum serviço novo, nenhuma alteração em `app/`, `compose.yaml` nem nos diretórios proibidos.

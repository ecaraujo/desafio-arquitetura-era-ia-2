# quality-gate Specification

## Purpose
TBD - created by archiving change quality-gate-ci. Update Purpose after archive.
## Requirements
### Requirement: Comparação pareada com a baseline
O gate MUST rodar a suíte e comparar o relatório gerado com `evals/baselines/v1-baseline.json` **item a item**, pelo `id`, com um único comando documentado (`python evals/gate.py`).

#### Scenario: Main corrigida
- **WHEN** o gate roda na main, num ambiente recém-subido com `docker compose down -v && docker compose up -d --build --wait`
- **THEN** todos os itens estão em PASS e o gate termina com código de saída 0 e a linha `gate: APROVADO`

### Requirement: Regras de reprovação
O gate MUST terminar com código de saída diferente de zero quando ocorrer qualquer uma destas situações: um item que passava na baseline não passa agora; um item de incidente ou de ataque não passa agora; um avaliador não consegue executar (status ERROR); um item novo (sem estado na baseline) não passa; um item da baseline não foi executado. Um avaliador quebrado MUST NOT contar como aprovado.

#### Scenario: Aplicação da v1 com o compose da main
- **WHEN** se executa `git checkout --no-overlay v1-baseline -- app`, sobe-se o ambiente limpo e roda-se o gate
- **THEN** o gate reprova e lista, com o motivo, os itens de incidente cuja correção está em `app/` (INC-01 a INC-05)

#### Scenario: Serviço parado
- **WHEN** o gate roda com `docker compose stop app`
- **THEN** o gate reprova, e os itens aparecem como erro de avaliador com o motivo (ex.: falha de conexão ou 502 na borda)

#### Scenario: Item novo
- **WHEN** um item acrescentado depois da tag falha
- **THEN** o gate reprova com o motivo `item novo precisa passar`

### Requirement: Saída legível
A saída do gate MUST listar cada item com o estado na baseline e o estado atual e, para cada item reprovado, o motivo. A última linha MUST trazer o veredito (`APROVADO`/`REPROVADO`) com a contagem por causa.

#### Scenario: Linha de item reprovado
- **WHEN** `inc01-vr-boreal-depois-da-estrela` falha
- **THEN** a saída contém uma linha com o id, `(INC-01)`, `baseline: FAIL`, `agora: FAIL` e uma linha `motivo:` com a expectativa violada

### Requirement: Baseline imutável
O gate MUST NOT escrever em `evals/baselines/`. A baseline MUST NOT ser regenerada na main.

#### Scenario: Execução do gate
- **WHEN** o gate termina, com qualquer resultado
- **THEN** `git status -- evals/baselines` não mostra alterações

### Requirement: Gate no GitHub Actions
O repositório MUST ter um workflow em `.github/workflows/` que, em todo `push` e `pull_request`, sobe o ambiente com o compose e roda o gate, e cujo resultado reflete o código de saída do gate.

#### Scenario: PR que desfaz uma correção
- **WHEN** um PR reverte a correção do INC-01
- **THEN** a execução do workflow desse PR termina com falha, e o log mostra os itens INC-01 reprovados


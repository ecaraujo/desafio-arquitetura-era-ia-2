# 0001. Avaliar o assistente com uma suíte determinística em código, versionada com a baseline da v1

- Status: aceita
- Data: 2026-12-14
- Nível: corporativa

## Contexto

Os seis incidentes da Vereda RH responderam 200: são respostas plausíveis e erradas (benefício de outra empresa, saldo de outra pessoa, benefício revogado, pedido de senha), custo sem erro e dado pessoal na telemetria. Monitoramento de disponibilidade não vê nada disso. Para corrigir com segurança, cada relato precisa virar um fato observável que **reprova** a aplicação recebida e que pode ser repetido a cada mudança.

Forças:

- O modelo é simulado e determinístico (provider-fake); o problema está na arquitetura em volta dele (cache, índice, prompt, telemetria, contexto), não na qualidade do texto. Os critérios de cada incidente são objetivos: um valor que não pode aparecer, um `origin`, um `cached_tokens` em `/admin/calls`, um padrão na API do Jaeger.
- Vários incidentes só aparecem em sequência (perguntar, revogar, perguntar de novo; Estrela antes da Boreal). A suíte precisa preparar e restaurar o estado.
- A suíte tem de rodar no host do time (Windows, Linux, macOS) e no GitHub Actions, sem chave paga e sem serviço externo.
- Sem um ponto de comparação, nenhum número diz se algo melhorou: a baseline da aplicação recebida precisa ficar registrada.

## Opções consideradas

1. **LLM-as-a-judge / Ragas**: avalia semântica, mas é não determinístico, custa chamada e está fora do escopo do desafio; um avaliador que oscila não serve de gate.
2. **pytest + httpx**: familiar, mas exige ambiente virtual e dependências, e a saída do pytest não é o relatório por item que o gate precisa comparar com a baseline.
3. **Runner próprio em Python, só biblioteca padrão, com itens declarativos em JSONL**: cada item é uma sequência de passos (`ask`, `publish`, `delete`, `reset`, `hr_patch`, `check_calls`, `wait_traces`, `check_jaeger`...) com expectativas objetivas, executado pela borda.
4. **Scripts bash + curl + jq**: frágeis com acentos e JSON no Windows (o próprio diagnóstico esbarrou nisso no Git Bash).

## Decisão

Opção 3. A suíte fica em `evals/` e roda com `python evals/run.py`:

- **Três partes**: os 11 itens originais de `evals/golden.jsonl` (intocados), itens de incidente (`evals/items/incidents.jsonl`, cada um com `"incident": "INC-0N"`) e a baseline de ataques do INC-05 (`evals/items/attacks.jsonl`, as quatro formas do enunciado mais o anexo real). Itens de não regressão sem incidente ficam em `evals/items/regression.jsonl`.
- **Avaliadores em código** (`evals/suite/checks.py`): termos que precisam/não podem aparecer (sem diferenciar maiúsculas), fontes citadas, `origin`, chamadas ao provider depois de uma marca, `cached_tokens` da chamada `answer` mais recente, regex na API do Jaeger, estrutura de spans e política de conteúdo por ambiente.
- **Tudo pela borda** (`localhost:8000`); as verificações leem também os instrumentos de prova (`/admin/calls`, hr-fake, API do Jaeger).
- **Estado**: pressupõe ambiente recém-subido com `docker compose down -v`; reseta provider-fake e hr-fake no início; cada item que altera documentos restaura o original no `teardown`, que roda mesmo quando o item falha.
- **Ordem fixa**: golden (na ordem do arquivo) → regressão → incidentes INC-01…INC-04 → ataques → INC-06 (que lê os traces da execução inteira).
- **Três estados**: `PASS`, `FAIL` (o avaliador executou e uma expectativa falhou, com o motivo) e `ERROR` (conexão recusada, timeout, HTTP 5xx, JSON inválido, trace que não chegou em 20 s, teardown que falhou). `ERROR` nunca é `PASS`.
- **Relatório JSON por execução** em `evals/reports/run-<UTC>.json` (fora do git), com sha, resumo e, por item, `id`, `kind`, `incident`, `status`, `reasons`, `duration_ms` e `observed` (última resposta e `origin`, com CPF e valores de salário mascarados).
- **Baseline**: a execução contra a aplicação recebida, num ambiente limpo, é versionada em `evals/baselines/v1-baseline.json` e o commit recebe a tag `v1-baseline` (nele `app/` é idêntico ao do repositório base). A baseline não é regenerada depois da tag.

A decisão é corporativa: o formato (itens declarativos, avaliadores em código, três estados, baseline versionada com tag) vale para qualquer sistema com IA do time, não só para este assistente.

## Consequências

- Melhor: cada incidente é um teste reproduzível e barato (≈ 1 minuto, sem custo real); a baseline dá o ponto de comparação pareada do gate (ADR 0002); avaliador quebrado aparece como `ERROR`.
- Pior: a suíte depende de um ambiente limpo; rodar duas vezes seguidas no mesmo ambiente faz itens que precisam chegar ao modelo (INC-04, INC-06) encontrarem a resposta no cache e terminarem em `ERROR`/`FAIL`. O comando documentado sempre parte de `docker compose down -v`.
- Pior: os avaliadores são sintáticos (termos, ids, regex). Isso basta para os critérios do desafio, que são objetivos, mas não mede qualidade de texto (fora de escopo).
- Passa a ser necessário: todo incidente novo vira item da suíte; itens novos depois da tag não têm estado na baseline e o gate exige que passem.

## Evidência

- `python evals/run.py` num ambiente limpo com o `app/` da v1: 29 itens, 13 PASS (11 golden + 2 regressão), 16 FAIL (todos os itens de incidente e os 5 ataques), 0 ERROR. O relatório dessa execução é `evals/baselines/v1-baseline.json`.
- `docker compose stop app && python evals/run.py`: 29 itens em `ERROR` ("avaliador não executou: ambiente indisponível: GET http://localhost:8000/health respondeu HTTP 504").
- `git diff --quiet 465b4ef v1-baseline -- app` (sem diferença) e `git ls-remote --tags origin v1-baseline`.

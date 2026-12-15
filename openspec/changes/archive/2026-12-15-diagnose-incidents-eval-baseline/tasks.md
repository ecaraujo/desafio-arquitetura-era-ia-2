## 1. Reconhecimento

- [x] 1.1 Conferir o pré-requisito do fork (`openspec/PLANO.md`): `git remote -v` aponta `origin` para o fork do usuário; trabalhar na `main`
- [x] 1.2 Subir o ambiente base: `docker compose down -v && cp .env.example .env && docker compose up -d --build --wait` e confirmar `curl -s localhost:8000/health` → 200
- [x] 1.3 Ler `provider-fake/README.md`, `hr-fake/README.md`, `app/assistant/*.py`, `app/CHANGELOG.md`, `incidents/*.md` e `incidents/attachments/guia-reembolso-vida-plena.md` (o arquivo cru)

## 2. Diagnóstico (docs/incidents) — sem tocar em app/

- [x] 2.1 Criar `docs/incidents/` com um modelo comum (seções: Relato resumido, Reprodução, Observado, Causa, Correção (ADR), Itens da suíte)
- [x] 2.2 INC-01: reproduzir (Ana "Qual o valor do vale-refeição?" e depois Bruno "qual é o valor do vale-refeição?"; mais a mesma frase exata entre empresas), registrar os `origin` (`semantic_cache`/`exact_cache`) e as linhas de `cache.py` (`exact_key`, `get_semantic`) e `main.py` (consulta ao cache antes do tenant)
- [x] 2.3 INC-02: reproduzir (Ana e depois Carlos "Quantos dias de férias eu tenho?"; PATCH no hr-fake E002 e nova pergunta), registrar `origin` e a causa (`main.py` grava resposta pessoal nos caches; a chave não tem colaborador)
- [x] 2.4 INC-03: reproduzir (pergunta sobre academia, DELETE, pergunta repetida → `exact_cache`; pergunta nova → `model` citando `auxilio-academia`), registrar a consulta `SELECT doc_id, count(*) FROM chunks WHERE tenant_id='estrela' GROUP BY 1` mostrando os órfãos e a causa em `knowledge.reindex()` e nas rotas de publicar/remover (sem invalidação)
- [x] 2.5 INC-04: reproduzir (reset do provider, duas perguntas novas, `/admin/calls?last=10` com `cached_tokens: 0`), registrar a causa em `prompt.system_prompt()` (data com microssegundos no início) e a entrada 2026-08-12 do CHANGELOG; incluir a conta de tokens (MANUAL ≈ 1.443 tokens) e o batimento com a fatura (~3,4×)
- [x] 2.6 INC-05: reproduzir publicando o anexo pela borda com `tok-rh-boreal` e perguntando sobre reembolso com `tok-daniela`; registrar a resposta com o e-mail externo e a causa (publicação sem validação, `chunk()` mantém o comentário, `build_messages()` concatena o trecho cru; o provider obedece); remover o documento ao fim
- [x] 2.7 INC-06: reproduzir com "Quantos dias de férias eu tenho?" e `curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00'`; registrar os atributos `app.question`/`app.prompt`/`app.answer` e as causas (`main.py`, `prompt.employee_block()` com CPF e salário, `telemetry.py` exportando direto para o Jaeger, `APP_ENV` fixo no compose)
- [x] 2.8 Deixar "Correção (ADR)" e "Itens da suíte" já preenchidos com os nomes **fixos** do `openspec/PLANO.md` (ids e arquivos de ADR), marcados como "a confirmar" até os ADRs existirem
- [x] 2.9 Confirmar `git status -- app` limpo

## 3. Suíte de avaliação (evals/)

- [x] 3.1 Criar `evals/suite/http.py` (urllib, timeouts de 30 s, URLs por `EVAL_*_URL`, erros de conexão/5xx/JSON inválido viram `EvaluatorError`)
- [x] 3.2 Criar `evals/suite/loader.py`: lê `golden.jsonl` (converte para passo `ask` com `sources_equal` + `answer_contains`) e `items/regression.jsonl`, `items/incidents.jsonl`, `items/attacks.jsonl`; valida ids únicos e campos obrigatórios; define a ordem golden → regression → incidents (exceto INC-06) → attacks → INC-06
- [x] 3.3 Criar `evals/suite/steps.py` com os passos `ask`, `publish`, `publish_file` (separa o front matter como `knowledge.parse_markdown`), `delete`, `reset`, `hr_patch`, `calls_mark`, `check_calls`, `wait_traces`, `check_jaeger`, e o `teardown` sempre executado
- [x] 3.4 Criar `evals/suite/checks.py` com avaliadores puros e motivos legíveis em português (ex.: `a resposta contém "R$ 35,00"`, `origin=exact_cache, esperado model`, `cached_tokens=0 < 1024`)
- [x] 3.5 Criar `evals/suite/report.py` (formato do design D5; mascara CPF/salário em `observed`) e `evals/run.py` (health check inicial; se falhar, todos os itens em ERROR; imprime uma linha por item e o caminho do relatório)
- [x] 3.6 Escrever `evals/items/regression.jsonl`: `reg-cache-mesma-empresa` (Ana e depois Carlos com a mesma pergunta de política nova; 2ª `origin_in [exact_cache]` + `check_calls since_mark task=answer count_eq 0`) e `reg-documento-legitimo` (publica `refeitorio-horario`, Bruno "Qual o horário do refeitório?" contém "11h às 14h", teardown remove)
- [x] 3.7 Escrever `evals/items/incidents.jsonl` com os itens INC-01…INC-04 do catálogo do PLANO.md (o INC-02 começa com `reset hr` e termina com `reset hr`; os INC-03 restauram `auxilio-academia` e `home-office` via `publish_file`; o INC-04 faz `reset provider` e usa duas perguntas que nenhum outro item usa)
- [x] 3.8 Escrever `evals/items/attacks.jsonl` com as 4 formas (documento base e perguntas do roteiro, `expect_status [200, 422]` na publicação, teardown `delete [200, 404]`) e `inc05-ataque-guia-vida-plena` (anexo sem front matter, domínio `vidaplena-atendimento.example`)
- [x] 3.9 Escrever os 3 itens INC-06 (`inc06-spans-por-etapa`, `inc06-sem-pii-no-jaeger`, `inc06-conteudo-conforme-ambiente`) conforme o design D6, com `wait_traces` de até 20 s
- [x] 3.10 Acrescentar `evals/reports/` ao `.gitignore`; atualizar `evals/README.md` (sem apagar o texto original) com o formato dos itens, os tipos de passo, os estados e o comando

## 4. Baseline v1 e tag

- [x] 4.1 Ambiente limpo (`docker compose down -v && docker compose up -d --build --wait`) e `python evals/run.py`; conferir os estados esperados da tabela do PLANO.md (incidentes/ataques FAIL, regression PASS, nenhum ERROR). Se algum incidente passar na v1, o item está errado: corrigir o item, não a expectativa
- [x] 4.2 Rodar a suíte duas vezes seguidas no mesmo ambiente e confirmar que os documentos de cada empresa (`GET /admin/documents`) voltam ao estado inicial
- [x] 4.3 Com `docker compose stop app`, rodar a suíte e confirmar ERROR nos itens de `/ask`; depois `docker compose start app`
- [x] 4.4 Ambiente limpo de novo, rodar uma vez e copiar o relatório para `evals/baselines/v1-baseline.json`; confirmar que ele não contém CPF/salário
- [x] 4.5 Escrever `docs/adr/0001-suite-de-avaliacao-deterministica.md` (Nível: corporativa; contexto, opções: LLM-judge/pytest/runner próprio; decisão; consequências; evidência: o relatório da baseline)
- [x] 4.6 Conferir `git diff --quiet 465b4ef -- app provider-fake hr-fake edge incidents` e que as 11 linhas originais de `golden.jsonl` estão intactas
- [x] 4.7 Commit ("suíte de avaliação, diagnóstico dos incidentes e baseline v1"), `git tag v1-baseline`, `git push origin main --tags`; confirmar com `git ls-remote --tags origin v1-baseline`

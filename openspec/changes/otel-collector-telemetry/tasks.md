## 1. Collector no compose

- [ ] 1.1 Criar `otel/collector.yaml`: receiver `otlp` (http 4318, grpc 4317), processors `transform/redact-pii` (design D2, contextos span, spanevent e resource) e `batch` (`timeout: 1s`), exporter `otlp/jaeger` (`jaeger:4317`, `tls.insecure: true`), pipeline `traces`
- [ ] 1.2 Adicionar o serviço `otel-collector` ao `compose.yaml` (imagem contrib com versão fixa, `command`, volume da config, `depends_on: jaeger`, sem porta no host)
- [ ] 1.3 No serviço `app`: `OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4318` e `depends_on.otel-collector: service_started` (no lugar de `jaeger`); manter `APP_ENV: production`
- [ ] 1.4 Criar `compose.development.yaml` (override com `APP_ENV: development` no `app`)
- [ ] 1.5 `docker compose down -v && docker compose up -d --build --wait` sobe sem erro; `docker compose logs otel-collector` sem erro de config; `docker compose config` mostra o `otel-collector` e o endpoint da app apontando para ele

## 2. Prova da redação antes de mexer na app

- [ ] 2.1 Ainda com o `app/` da v1 e o compose novo: rodar o roteiro do passo 3 (perguntas de saldo) e a busca por CPF/salários no Jaeger → 0
- [ ] 2.2 Rodar a suíte: `inc06-sem-pii-no-jaeger` passa já com o `app/` da v1 (redação no Collector); `inc06-spans-por-etapa` e `inc06-conteudo-conforme-ambiente` ainda falham

## 3. Instrumentação da aplicação

- [ ] 3.1 `config.py`: `CAPTURE_CONTENT = APP_ENV == "development"` e o default de `OTEL_EXPORTER_OTLP_ENDPOINT` para `http://otel-collector:4318`
- [ ] 3.2 `telemetry.py`: helper `set_content(span, key, value)` que respeita `CAPTURE_CONTENT`; manter `service.name` e `deployment.environment.name`
- [ ] 3.3 `llm.py`: span `chat <modelo>` com os atributos GenAI do design D4 (mapeando o `usage`), e `gen_ai.input.messages`/`gen_ai.output.messages` via `set_content`; span `embedding` em `embed()`
- [ ] 3.4 `main.py`: spans `cache.exact.lookup`, `cache.semantic.lookup`, `hr.get_employee`, `retrieval.search`, `prompt.build` e `cache.store`; raiz com `app.tenant_id`, `app.origin`, `app.personal_question`; remover `app.question`/`app.prompt`/`app.answer` incondicionais (passam por `set_content`) e `app.employee_id`
- [ ] 3.5 `prompt.py` + `hr.py`: `employee_block()` só inclui CPF/salário quando a pergunta trata deles (design D5)

## 4. Verificação

- [ ] 4.1 Ambiente limpo, pergunta inédita → no Jaeger (UI e API) o trace tem os spans da tabela D4, a raiz tem `app.tenant_id`/`app.origin` e o span do modelo tem os 4 atributos `gen_ai.*`
- [ ] 4.2 Em production: `grep -o "Quantos dias de férias eu tenho"` na API do Jaeger → 0, e nenhum atributo `gen_ai.input.messages`/`app.question`
- [ ] 4.3 `docker compose -f compose.yaml -f compose.development.yaml up -d --wait app` → nova pergunta → o span do modelo mostra as mensagens system e user com "Data e hora atual"; a busca por CPF/salários continua 0; voltar com `docker compose up -d --wait app`
- [ ] 4.4 Suíte/gate: os 3 itens INC-06 passam; o golden e as regressões continuam passando (`python evals/gate.py` ainda reprova só pelos INC-01…05)
- [ ] 4.5 Escrever `docs/adr/0003-politica-de-telemetria.md` (Nível: corporativa; opções: não capturar nunca / capturar sempre e redigir / captura por ambiente + minimização na app + redação no Collector; decisão; consequências: valores ≥ R$ 1.000 redigidos em dev; evidência: itens `inc06-*` e a rodada com o app da v1)
- [ ] 4.6 Completar `docs/incidents/INC-06.md` (ADR 0003 e os ids `inc06-*`); commit e push

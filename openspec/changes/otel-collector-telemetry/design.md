## Context

- Hoje: `telemetry.py` exporta OTLP/HTTP para `http://jaeger:4318`; `main.py` cria um span `ask` com `app.tenant_id`, `app.employee_id`, `app.question` e, quando vai ao modelo, `app.prompt` (a mensagem user inteira, com o bloco `[source: colaborador]`, que tem **CPF e salário**), `app.answer` e `app.total_tokens`.
- `compose.yaml` fixa `APP_ENV: production` em `environment:` (precedência sobre o `env_file`).
- Salários do hr-fake: `R$ 4.850,00`, `R$ 3.200,00`, `R$ 7.400,00`, `R$ 5.950,00`. CPF no formato `000.000.000-00`.
- Jaeger 2.16 recebe OTLP nativamente (gRPC 4317 / HTTP 4318 dentro da rede do compose).

## Goals / Non-Goals

**Goals:**
- App → Collector → Jaeger, com a redação no Collector como última barreira.
- Spans por etapa com nomes estáveis e atributos úteis ao suporte, sem conteúdo em production.
- Um único ponto de configuração para a captura de conteúdo.

**Non-Goals:**
- Tail sampling, métricas, logs via OTel, dashboards, Langfuse.
- Instrumentação automática do FastAPI/httpx/psycopg (gera spans sem controle sobre o conteúdo; fica fora).

## Decisions

### D1. Topologia
```
app ──OTLP/HTTP :4318──▶ otel-collector ──OTLP/gRPC :4317──▶ jaeger
```
- `compose.yaml`: serviço `otel-collector` com `image: otel/opentelemetry-collector-contrib:<versão fixa>` (fixar a versão estável mais recente disponível e testar), `command: ["--config=/etc/otelcol/config.yaml"]`, volume `./otel/collector.yaml:/etc/otelcol/config.yaml:ro` e `depends_on: jaeger`. Sem porta publicada no host (as portas do enunciado são 8000, 8090, 8091, 5432 e 16686).
- `app.environment.OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4318`, `app.depends_on.otel-collector: service_started` (no lugar de `jaeger`).
- A imagem contrib é distroless (sem shell): não tem healthcheck por comando. Se a config for inválida, o container sai com código 1 e o `--wait` falha, como o enunciado descreve.

### D2. Redação no Collector (`otel/collector.yaml`)
Processador `transform` (OTTL) aplicado aos atributos de span, de eventos de span e de recurso, antes do `batch`:
- CPF: `\d{3}\.\d{3}\.\d{3}-\d{2}` → `***.***.***-**`
- Salário rotulado: `(?i)(sal[aá]rio[^\n:]*:\s*)[^\n]+` → `$${1}[REDIGIDO]`
- Valores monetários com milhar: `\d{1,3}(?:\.\d{3})+,\d{2}` → `[VALOR REDIGIDO]` (cobre os salários mesmo sem rótulo; benefícios abaixo de R$ 1.000 não são afetados)
Lembretes do enunciado: no YAML do Collector `${...}` é variável de ambiente (grupo de captura = `$${1}`); a instrução OTTL inteira vai entre aspas simples, a string OTTL entre aspas duplas e cada `\` dobrado. A sintaxe de contexto (`context: span` + `attributes` × `span.attributes`) varia entre versões do contrib: validar com `docker compose logs otel-collector` na versão fixada.
*Alternativa considerada:* processador `redaction` (bloqueia por chave/valor, mas mascara o atributo inteiro e perde o contexto útil ao suporte); `attributes/delete` (apaga o atributo todo). O `transform` com regex preserva o resto da mensagem.

### D3. Captura de conteúdo por ambiente (uma configuração só)
- `config.py`: `APP_ENV = os.environ.get("APP_ENV", "production")` e `CAPTURE_CONTENT = APP_ENV == "development"`. Nenhum outro lugar decide isso.
- `telemetry.py`: helper `set_content(span, key, value)` que só grava quando `CAPTURE_CONTENT`.
- Em `development`: no span do modelo, `gen_ai.input.messages` (JSON com as mensagens system e user, como enviadas, incluindo a linha `Data e hora atual`) e `gen_ai.output.messages`; no span raiz, `app.question` e `app.answer`.
- Em `production`: nenhum desses atributos. O span raiz não tem `app.question`, `app.prompt` nem `app.answer`.
- `compose.development.yaml`:
  ```yaml
  services:
    app:
      environment:
        APP_ENV: development
  ```
  Subir em development: `docker compose -f compose.yaml -f compose.development.yaml up -d --wait app`. Voltar: `docker compose up -d --wait app`. Funciona igual em bash e PowerShell.
  *Alternativa:* `APP_ENV: ${APP_ENV:-production}` com variável de shell (sintaxe diferente por shell, e o `.env` do projeto também interpola: mais fácil de errar).

### D4. Spans por etapa (nomes estáveis, usados pela suíte)
| Span | Onde | Atributos (sem conteúdo) |
|---|---|---|
| `ask` (raiz) | main.py | `app.tenant_id`, `app.origin`, `app.personal_question` (bool) |
| `cache.exact.lookup` | main.py/cache.py | `app.cache.hit` |
| `embedding` | llm.py | `gen_ai.operation.name=embeddings`, `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `cache.semantic.lookup` | main.py/cache.py | `app.cache.hit`, `app.cache.similarity` |
| `hr.get_employee` | main.py/hr.py | `app.hr.found` (sem dados do colaborador) |
| `retrieval.search` | retrieval.py | `app.retrieval.top_k`, `app.retrieval.doc_ids` (ids de documentos, não conteúdo) |
| `prompt.build` | prompt.py | `app.prompt.context_blocks` |
| `chat gpt-fake-large` | llm.py | `gen_ai.operation.name=chat`, `gen_ai.provider.name=openai` (e/ou `gen_ai.system`), `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |
| `cache.store` | main.py | `app.cache.stored` |
`app.employee_id` sai do span raiz (minimização: o suporte correlaciona pelo trace id e pelo tenant).
Mapeamento do usage: `prompt_tokens` → input, `completion_tokens` → output, `prompt_tokens_details.cached_tokens` → cache_read (0 quando ausente). `llm.chat` passa a abrir o span do modelo, porque é o único componente que fala com o provider.

### D5. Minimização no prompt
`prompt.employee_block()` passa a incluir CPF e salário **somente** quando a pergunta menciona `cpf` ou `salário/salario` (regex no `hr.py`, junto de `is_personal`). Saldo de férias e benefícios continuam. Nome continua. Assim o dado pessoal não vai ao provider nem ao trace (em development) sem necessidade; o Collector continua sendo a última barreira.

## Risks / Trade-offs

- [Sintaxe do OTTL diferente entre versões do contrib] → fixar a versão; checar `docker compose logs otel-collector` e o item `inc06-sem-pii-no-jaeger`.
- [A regex de valores com milhar redige valores legítimos ≥ R$ 1.000 nos traces de development] → aceitável: só afeta telemetria; registrado no ADR 0003.
- [Provar que o Collector redige quando a app já não envia PII] → rodar a suíte com o `app/` da v1 (que envia CPF/salário) e o compose da main: `inc06-sem-pii-no-jaeger` precisa passar.
- [Jaeger demora para mostrar os spans] → `BatchSpanProcessor` com 1 s e `batch` do Collector com `timeout: 1s`.

## Migration Plan

`docker compose down -v && docker compose up -d --build --wait` (sem mudança de schema nesta etapa, mas o avaliador sempre parte do zero).

## Open Questions

- Nenhuma bloqueante.

## Notas de implementação

- Versão fixada: `otel/opentelemetry-collector-contrib:0.167.0` (a estável mais recente em 2026-12-14). Nela o alias de exportador `otlp` está descontinuado (usa-se `otlp_grpc/jaeger`) e o processador `batch` também (removido do pipeline; a aplicação já agrupa os spans no `BatchSpanProcessor` de 1 s). A sintaxe `context:` + `statements:` do `transform` foi validada sem avisos.
- Regex de salário rotulado ajustada para `(?i)(sal[aá]rio\s*:\s*)(R\$\s*)?[0-9][0-9.,]*` → grupo 1 + `[REDIGIDO]`: em development as mensagens vão serializadas em JSON (quebras de linha viram `\n` literal) e o `[^\n]+` do design apagaria o resto da mensagem.
- Nomes dos spans GenAI seguem a convenção `{operação} {modelo}`: `chat gpt-fake-large` e `embeddings text-embedding-fake` (no lugar de `embedding`). Mensagens no formato das semantic conventions (`role` + `parts`).
- Atributo extra `app.prompt.employee_sensitive_fields` (bool) no `prompt.build`, para o suporte saber se CPF/salário entraram no contexto sem ver o dado.

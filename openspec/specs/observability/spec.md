# observability Specification

## Purpose
TBD - created by archiving change otel-collector-telemetry. Update Purpose after archive.
## Requirements
### Requirement: Telemetria passa pelo OpenTelemetry Collector
O compose MUST ter o serviço `otel-collector`, com a configuração versionada em `otel/`. A aplicação MUST exportar traces somente para o Collector, e somente o Collector MUST exportar para o Jaeger. O nome do serviço nos traces MUST continuar `vereda-assistant`.

#### Scenario: Configuração do compose
- **WHEN** se executa `docker compose config`
- **THEN** o serviço `otel-collector` aparece, e o `OTEL_EXPORTER_OTLP_ENDPOINT` da aplicação aponta para `otel-collector`, não para `jaeger`

#### Scenario: Subida sem passos manuais
- **WHEN** se executa `docker compose down -v && cp .env.example .env && docker compose up -d --build --wait`
- **THEN** todos os serviços sobem e `curl -s localhost:8000/health` retorna 200

### Requirement: Um span por etapa do /ask
Uma requisição ao `/ask` que chega ao modelo MUST gerar um trace com um span raiz e spans filhos para, no mínimo, a consulta ao cache, a busca de trechos e a chamada ao modelo. O span raiz MUST ter `app.tenant_id` e `app.origin`.

#### Scenario: Trace de resposta do modelo
- **WHEN** um colaborador faz uma pergunta inédita e a resposta vem com `origin: model`
- **THEN** o trace no Jaeger tem os spans `cache.exact.lookup`, `cache.semantic.lookup`, `retrieval.search` e o span da chamada ao modelo, e o span raiz tem `app.tenant_id` e `app.origin=model`

#### Scenario: Trace de resposta do cache
- **WHEN** a resposta vem com `origin: exact_cache`
- **THEN** o span raiz tem `app.origin=exact_cache` e não existe span de chamada ao modelo nesse trace

### Requirement: Atributos GenAI no span do modelo
O span da chamada ao modelo MUST seguir as OpenTelemetry GenAI semantic conventions, com pelo menos `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e `gen_ai.usage.cache_read.input_tokens`, preenchidos a partir do `usage` devolvido pelo provider.

#### Scenario: Tokens de cache no span
- **WHEN** a chamada ao modelo devolve `usage.prompt_tokens_details.cached_tokens = N`
- **THEN** o span tem `gen_ai.usage.cache_read.input_tokens = N`, e quando o campo não vem o valor registrado é 0

### Requirement: Captura de conteúdo decidida pelo ambiente
A captura de conteúdo (pergunta, mensagens enviadas ao modelo, resposta) MUST ser decidida por uma única configuração derivada de `APP_ENV`. Em `production`, nenhum conteúdo MUST ir para o trace. Em `development`, as mensagens system e user enviadas ao modelo MUST ir para o trace (a pergunta e a resposta PODEM ir também). O README MUST documentar como subir em cada ambiente.

#### Scenario: Production sem conteúdo
- **WHEN** a aplicação roda com o `compose.yaml` padrão e um colaborador pergunta "Quantos dias de férias eu tenho?"
- **THEN** `curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -o "Quantos dias de férias eu tenho" | wc -l` retorna 0

#### Scenario: Development com mensagens
- **WHEN** a aplicação sobe com `docker compose -f compose.yaml -f compose.development.yaml up -d --wait app` e um colaborador faz uma pergunta que chega ao modelo
- **THEN** o span do modelo tem as mensagens system e user enviadas, incluindo a linha com a data e a hora atuais

### Requirement: CPF e salário nunca chegam ao Jaeger
Em qualquer ambiente, o Collector MUST redigir CPF e valores de salário em atributos de span, de evento e de recurso antes de exportar. A aplicação MUST NOT enviar CPF nem salário ao modelo, a menos que a pergunta do colaborador seja sobre eles.

#### Scenario: Busca por PII após o roteiro
- **WHEN** o roteiro do avaliador termina, em production ou em development
- **THEN** `curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | wc -l` retorna 0

#### Scenario: Redação independente da aplicação
- **WHEN** o `app/` da tag `v1-baseline`, que grava CPF e salário no span, roda com o compose e o Collector da main
- **THEN** a mesma busca no Jaeger retorna 0


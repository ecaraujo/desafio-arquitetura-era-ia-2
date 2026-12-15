## Why

INC-06: a auditoria do DPO achou CPF e salário de colaboradores nos traces de produção do Jaeger, que o time inteiro acessa e que ficam guardados por semanas. Ao mesmo tempo, o suporte precisa ver o que o assistente recebeu para investigar reclamações. Hoje a aplicação exporta direto para o Jaeger, grava pergunta, prompt e resposta em qualquer ambiente e tem um único span por requisição: não mostra **onde** a cadeia falha (cache, busca, contexto, modelo). O requisito 3 pede o Collector como ponto de decisão, spans por etapa com GenAI semantic conventions, captura de conteúdo decidida pelo ambiente e redação de PII antes do backend.

## What Changes

- Novo serviço `otel-collector` no `compose.yaml` (imagem `otel/opentelemetry-collector-contrib`, com versão fixada), com a configuração versionada em `otel/collector.yaml`: recebe OTLP da aplicação, **redige CPF e valores de salário** e exporta para o Jaeger. A aplicação deixa de exportar para o Jaeger.
- Novo `compose.development.yaml` (override) que sobe a aplicação com `APP_ENV=development`; o `compose.yaml` continua em `production`.
- `app/assistant/config.py`: uma configuração só, `CAPTURE_CONTENT`, derivada de `APP_ENV`, e o endpoint OTLP default no Collector.
- `app/assistant/main.py` e `llm.py`: um span por etapa (cache exato, embedding, cache semântico, dados do colaborador, busca, montagem do prompt, chamada ao modelo, gravação no cache). O span do modelo segue as GenAI semantic conventions (`gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens`). O span raiz mantém `app.tenant_id` e `app.origin`.
- Conteúdo (pergunta, mensagens enviadas ao modelo, resposta) só vai para o trace em `development`; em `production`, nenhum.
- `app/assistant/prompt.py`: minimização. CPF e salário só entram no contexto do modelo quando a pergunta é sobre eles.
- ADR 0003 (política de telemetria).

## Capabilities

### New Capabilities
- `observability`: pipeline de traces via Collector, spans por etapa, atributos GenAI, política de captura por ambiente e redação de PII.

### Modified Capabilities
<!-- nenhuma -->

## Impact

- `compose.yaml` (novo serviço, endpoint OTLP da aplicação), `compose.development.yaml` (novo), `otel/collector.yaml` (novo).
- `app/assistant/config.py`, `telemetry.py`, `main.py`, `llm.py`, `prompt.py`.
- O compose da main continua compatível com o `app/` da v1: a v1 lê `OTEL_EXPORTER_OTLP_ENDPOINT` do ambiente e passa a exportar para o Collector, que a redige.
- Itens da suíte que passam a ser PASS: `inc06-spans-por-etapa`, `inc06-sem-pii-no-jaeger`, `inc06-conteudo-conforme-ambiente`.

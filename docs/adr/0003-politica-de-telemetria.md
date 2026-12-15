# 0003. Telemetria por etapa via Collector, conteúdo só em development e redação de PII no Collector

- Status: aceita
- Data: 2026-12-14
- Nível: corporativa

## Contexto

[INC-06](../incidents/INC-06.md): a auditoria do DPO achou CPF e salário de colaboradores nos traces do Jaeger de produção, que todo o time de engenharia acessa e que ficam guardados por semanas. Na aplicação recebida:

- o span único `ask` gravava `app.question`, `app.prompt` (a mensagem inteira enviada ao modelo) e `app.answer` em qualquer ambiente;
- `prompt.employee_block()` colocava CPF e salário no contexto de **toda** pergunta pessoal, mesmo sobre férias;
- a aplicação exportava direto para o Jaeger: não havia ponto nenhum onde filtrar o que sai;
- havia um span só por requisição: o trace mostrava que a resposta foi ruim, mas não em qual etapa (cache, busca, contexto, modelo).

Ao mesmo tempo, o suporte precisa ver o que o assistente recebeu para investigar reclamações. As duas coisas precisam ser verdade juntas.

## Opções consideradas

1. **Nunca capturar conteúdo**: resolve o DPO, mas o suporte perde a investigação (inclusive para confirmar que o modelo recebeu a data e a hora, INC-04).
2. **Capturar sempre e redigir só no Collector**: o suporte vê tudo, mas a proteção depende de uma lista de padrões; qualquer dado pessoal fora dela (endereço, conta bancária) vaza em produção.
3. **Captura decidida pelo ambiente + minimização na aplicação + redação no Collector** (defesa em camadas): em production nada de conteúdo; em development as mensagens enviadas ao modelo, para investigar; a aplicação não manda CPF/salário ao modelo sem necessidade; e o Collector redige CPF e salário de qualquer atributo, em qualquer ambiente, como última barreira.
4. **Processador `redaction` do Collector** (lista de chaves permitidas/bloqueadas): mascara o atributo inteiro e perde o contexto útil ao suporte. `attributes/delete`: idem.

## Decisão

Opção 3.

- **Topologia**: `app --OTLP/HTTP :4318--> otel-collector --OTLP/gRPC :4317--> jaeger`. Serviço `otel-collector` no `compose.yaml` (imagem `otel/opentelemetry-collector-contrib:0.167.0`, versão fixa, sem porta no host), configuração em [otel/collector.yaml](../../otel/collector.yaml). `OTEL_EXPORTER_OTLP_ENDPOINT` da aplicação aponta para `http://otel-collector:4318` (também o default no código); o Jaeger só recebe do Collector. O `service.name` continua `vereda-assistant`.
- **Redação no Collector** (processador `transform/redact-pii`, OTTL `replace_all_patterns` sobre atributos de recurso, span e evento de span):
  - CPF `\d{3}\.\d{3}\.\d{3}-\d{2}` → `***.***.***-**`;
  - valor depois do rótulo `Salário:` → `Salário: [REDIGIDO]` (qualquer faixa de valor);
  - valores monetários com separador de milhar `\d{1,3}(\.\d{3})+,\d{2}` → `[VALOR REDIGIDO]` (pega salário sem rótulo).
- **Uma configuração só** para a captura: `config.CAPTURE_CONTENT = APP_ENV == "development"`; todo atributo de conteúdo passa por `telemetry.set_content()`, que não grava nada fora de development. Em development: `gen_ai.input.messages` (mensagens system e user, como enviadas, incluindo `Data e hora atual`) e `gen_ai.output.messages` no span do modelo, `app.question` e `app.answer` na raiz. Em production: nenhum desses atributos.
- **Ambientes**: `compose.yaml` sobe em production (`APP_ENV: production` em `environment:`); `compose.development.yaml` é um override que troca para development: `docker compose -f compose.yaml -f compose.development.yaml up -d --wait app`; voltar com `docker compose up -d --wait app`. Mesmo comando em bash e PowerShell.
- **Minimização na aplicação**: `employee_block()` só inclui CPF e salário quando a pergunta é sobre eles (`hr.asks_sensitive`: cpf, salário, remuneração, holerite). `app.employee_id` saiu do span raiz.
- **Spans por etapa** (nomes estáveis): `ask` (raiz: `app.tenant_id`, `app.origin`, `app.personal_question`), `cache.exact.lookup` (`app.cache.hit`), `embeddings text-embedding-fake`, `cache.semantic.lookup` (`app.cache.hit`, `app.cache.similarity`), `hr.get_employee` (`app.hr.found`), `retrieval.search` (`app.retrieval.top_k`, `app.retrieval.doc_ids`), `prompt.build` (`app.prompt.context_blocks`, `app.prompt.employee_sensitive_fields`), `chat gpt-fake-large`, `content.guard` (`app.guard.blocked`, `app.guard.rule`; ADR 0007) e `cache.store` (`app.cache.stored`, `app.cache.skipped`). As rotas de documentos abrem `documents.publish` e `documents.delete` (ADR 0006). O span do modelo segue as GenAI semantic conventions: `gen_ai.operation.name=chat`, `gen_ai.provider.name=openai`, `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens` (`prompt_tokens`), `gen_ai.usage.output_tokens` (`completion_tokens`) e `gen_ai.usage.cache_read.input_tokens` (`prompt_tokens_details.cached_tokens`, 0 quando ausente). Os spans do modelo e de embeddings são abertos em `llm.py`, o único componente que fala com o provider.

A decisão é corporativa: "conteúdo só por ambiente, numa configuração só; minimização na origem; redação no Collector como última barreira" vale para qualquer sistema do time que mande dados de pessoas a um modelo.

## Consequências

- Melhor: o DPO tem duas barreiras independentes (a aplicação não captura; o Collector redige mesmo o que alguém capturar por engano amanhã); o suporte vê em development exatamente o que o modelo recebeu; o trace mostra em qual etapa a resposta se decidiu (`app.origin`, `app.cache.hit`, `app.retrieval.doc_ids`, tokens e cache do provider).
- Pior: a redação por padrão de valor com milhar também mascara valores legítimos ≥ R$ 1.000 na telemetria (ex.: o vale-alimentação de R$ 900,00 aparece; um benefício de R$ 1.200,00 apareceria como `[VALOR REDIGIDO]`). Só afeta o trace, não a resposta.
- Pior: a redação cobre os padrões conhecidos (CPF, salário). Outros dados pessoais dependem da minimização na aplicação e de production não capturar conteúdo (risco residual no threat model).
- Passa a ser necessário: subir em development só para investigação e voltar para production; manter a versão do Collector fixa (a sintaxe do OTTL muda entre versões: na 0.167 o exportador `otlp` virou `otlp_grpc` e o processador `batch` foi descontinuado, por isso a configuração não usa nenhum dos dois).

## Evidência

- `docker compose config` mostra o serviço `otel-collector` e `OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4318` na aplicação.
- Redação independente da aplicação: com o `app/` da v1 (que grava `app.prompt` com CPF e salário) e o compose/Collector novos, `inc06-sem-pii-no-jaeger` passou e o atributo ficou `... CPF: ***.***.***-** | Salário: [REDIGIDO] | Saldo de férias disponível: 18 dias ...`.
- Itens da suíte: `inc06-spans-por-etapa`, `inc06-sem-pii-no-jaeger` e `inc06-conteudo-conforme-ambiente` passam na main (FAIL na baseline).
- Production: `curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -o "Quantos dias de férias eu tenho" | wc -l` → 0; busca por CPF/salários → 0.
- Development (`compose.development.yaml`): o span `chat gpt-fake-large` tem `gen_ai.input.messages` com os papéis `system` e `user`, o system com a linha `Data e hora atual: ...`; para "Qual é o meu CPF e o meu salário?" a mensagem user chega ao Jaeger como `CPF: ***.***.***-**` / `Salário: [REDIGIDO]`; busca por CPF/salários → 0.

# Vereda RH: assistente com IA em produção, do incidente à arquitetura confiável

Entrega do desafio. O enunciado original está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2) e numa cópia em [openspec/ENUNCIADO.md](openspec/ENUNCIADO.md).

## Visão geral

O assistente de RH da Vereda (FastAPI, Postgres/pgvector, provider no formato OpenAI) acumulou seis incidentes que nunca deram erro. Cada um foi reproduzido pela borda, teve a causa localizada no código ([docs/incidents/](docs/incidents/)) e virou itens de uma suíte de avaliação determinística ([evals/](evals/)). A suíte reprova a aplicação recebida, e esse resultado está congelado em [evals/baselines/v1-baseline.json](evals/baselines/v1-baseline.json), na tag `v1-baseline`.

As correções ficam fora do modelo:
- **Cache de respostas:** a empresa entra na chave dos dois caches, e respostas pessoais não são cacheadas.
- **Reindexação:** a reindexação reconcilia o índice com os documentos e invalida as respostas da empresa quando a base dela muda.
- **Prompt:** o bloco fixo vem primeiro e a data e a hora vêm depois, para o cache de prefixo do provider voltar a valer.
- **Conteúdo hostil:** uma política barra conteúdo hostil na publicação, e uma guarda revisa a saída do `/ask`.
- **Telemetria:** sai por um OpenTelemetry Collector que redige CPF e salário. Há um span por etapa e atributos GenAI, e o conteúdo só é capturado em development.

Um gate pareado compara cada execução da suíte com a baseline, item a item, e roda localmente e no GitHub Actions. As decisões estão em [ADRs](docs/adr/) e no [threat model](docs/threat-model.md).

## Como rodar

Pré-requisitos:
- Docker com Compose v2 e Python 3.12 ou mais novo. A suíte e o gate usam só a biblioteca padrão; não há `pip install`.
- As portas `8000`, `8090`, `8091`, `5432` e `16686` livres no host. Um Postgres local na `5432` impede a subida; libere a porta antes.

Os comandos de compose e Python são iguais em bash e PowerShell. Nos comandos `curl` do roteiro, use `curl.exe` no PowerShell, porque lá `curl` é um alias de `Invoke-WebRequest`.

> **Windows e finais de linha.** O [.gitattributes](.gitattributes) (`* text=auto eol=lf`) força LF no checkout. Sem ele, um Git com `core.autocrlf=true` copia os `.md` de `app/knowledge_base/` para a imagem com CRLF. A aplicação então não reconhece o front matter, e a base indexada sai diferente da do Linux/CI. Nenhum arquivo versionado mudou por causa disso.

### Production (padrão)

```
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
curl -s localhost:8000/health
```

O `compose.yaml` sobe a aplicação com `APP_ENV: production`: nenhum conteúdo (pergunta, mensagens ao modelo, resposta) vai para o trace. Jaeger: http://localhost:16686.

### Development

```
docker compose -f compose.yaml -f compose.development.yaml up -d --wait app
```

O override [compose.development.yaml](compose.development.yaml) troca só `APP_ENV` para `development`. O trace passa a mostrar as mensagens enviadas ao modelo, incluindo `Data e hora atual: ...` no fim da mensagem system. O Collector continua redigindo CPF e salário.

### Voltar para production

```
docker compose up -d --wait app
```

### Suíte

```
python evals/run.py
```

Roda os 29 itens pela borda e grava `evals/reports/run-<data>.json`. Sempre termina com código 0; quem decide é o gate. Detalhes em [evals/README.md](evals/README.md).

### Gate

```
docker compose down -v && docker compose up -d --build --wait
python evals/gate.py
```

> **A suíte e o gate exigem um ambiente recém-subido** (`docker compose down -v` antes). Os itens de INC-04 e INC-06 precisam que as perguntas cheguem ao modelo. Numa segunda execução no mesmo ambiente, as respostas vêm do cache, e esses itens terminam em `FAIL`/`ERROR`.

### Testes unitários

```
python -m unittest discover -s tests -v
```

Cobrem a política de conteúdo do INC-05 ([tests/test_content_policy.py](tests/test_content_policy.py)).

## Incidentes

| Incidente | Resumo |
|---|---|
| [INC-01](docs/incidents/INC-01.md) | Uma empresa recebia a resposta de outra, porque a chave do cache exato e a busca do semântico ignoravam a empresa. |
| [INC-02](docs/incidents/INC-02.md) | Um colaborador recebia o saldo de férias de outro, e saldo corrigido no RH não aparecia: respostas pessoais iam para o cache compartilhado. |
| [INC-03](docs/incidents/INC-03.md) | Um benefício revogado continuava oferecido: a reindexação não apagava trechos órfãos e os caches não eram invalidados. |
| [INC-04](docs/incidents/INC-04.md) | A fatura subiu cerca de 3,4×: data e hora no início do system prompt zeravam o cache de prefixo do provider. |
| [INC-05](docs/incidents/INC-05.md) | Um documento hostil na base fazia o assistente pedir CPF e senha por e-mail externo (injeção indireta). |
| [INC-06](docs/incidents/INC-06.md) | CPF e salário apareciam nos traces: prompt inteiro gravado no span e exportação direta ao Jaeger. |

## Observabilidade

A topologia é `app --OTLP/HTTP:4318--> otel-collector --OTLP/gRPC:4317--> jaeger`. O serviço `otel-collector` está no [compose.yaml](compose.yaml), e a configuração em [otel/collector.yaml](otel/collector.yaml). A aplicação não fala com o Jaeger. Decisão no [ADR 0003](docs/adr/0003-politica-de-telemetria.md).

Spans de uma pergunta (`service.name = vereda-assistant`):

| Span | Etapa | Atributos |
|---|---|---|
| `ask` (raiz) | requisição `/ask` | `app.tenant_id`, `app.origin` (`model`, `exact_cache` ou `semantic_cache`), `app.personal_question`. Só em development: `app.question` e `app.answer` |
| `cache.exact.lookup` | cache exato | `app.cache.hit`; `app.cache.skipped=personal` em pergunta pessoal |
| `embeddings text-embedding-fake` | embedding da pergunta | `gen_ai.operation.name=embeddings`, `gen_ai.provider.name`, `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `cache.semantic.lookup` | cache semântico | `app.cache.hit`, `app.cache.similarity`; `app.cache.skipped` |
| `hr.get_employee` | dados do colaborador (só em pergunta pessoal) | `app.hr.found` |
| `retrieval.search` | busca vetorial | `app.retrieval.top_k`, `app.retrieval.doc_ids` |
| `prompt.build` | montagem do prompt | `app.prompt.context_blocks`, `app.prompt.employee_sensitive_fields` |
| `chat gpt-fake-large` | chamada ao modelo | `gen_ai.operation.name=chat`, `gen_ai.provider.name=openai`, `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens`. Só em development: `gen_ai.input.messages` e `gen_ai.output.messages` |
| `content.guard` | guarda de saída (INC-05) | `app.guard.blocked`, `app.guard.rule` |
| `cache.store` | gravação nos caches | `app.cache.stored`, `app.cache.skipped` (`personal` ou `guard`) |

As rotas de documentos geram os spans abaixo:
- `documents.publish`, com `app.content_policy.rejected` e `app.content_policy.rules`;
- `documents.delete`;
- nas duas: `app.tenant_id`, `app.doc_id`, `app.reindex.indexed`, `app.reindex.removed`, `app.cache.invalidated` e as contagens.

**Política de captura de conteúdo.** Uma configuração só, `config.CAPTURE_CONTENT = (APP_ENV == "development")`. Todo atributo de conteúdo passa por `telemetry.set_content()`, que não grava nada fora de development. Em production, o trace não tem a pergunta, as mensagens nem a resposta, e o id do colaborador também não vai para o trace.

**Onde a redação acontece**, em duas camadas:
1. **Na aplicação (minimização).** CPF e salário só entram no contexto do modelo quando a pergunta é sobre eles (`hr.asks_sensitive`).
2. **No Collector, a última barreira** (processador `transform/redact-pii`, OTTL `replace_all_patterns` sobre atributos de recurso, span e evento). As regras:
   - CPF vira `***.***.***-**`;
   - o valor depois de `Salário:` vira `[REDIGIDO]`;
   - valores com separador de milhar viram `[VALOR REDIGIDO]`.

   Isso vale até para uma versão da aplicação que ainda grave o prompt: no passo 8 do roteiro, o `app/` da v1 passa no item `inc06-sem-pii-no-jaeger`.

## Gate e CI

O gate ([evals/gate.py](evals/gate.py), [ADR 0002](docs/adr/0002-regras-do-gate.md)) roda a suíte e compara o resultado, item a item, com `evals/baselines/v1-baseline.json`. Para comparar um relatório já gravado, use `--report ARQUIVO`; para outra baseline, `--baseline`.

| Regra | Reprova quando |
|---|---|
| Erro de avaliador | qualquer item termina em `ERROR`: ambiente fora do ar, timeout, Jaeger sem traces |
| Incidente/ataque | qualquer item com `incident` não está `PASS` |
| Regressão | um item `PASS` na baseline não está `PASS` agora |
| Item novo | um item que não existe na baseline não está `PASS` |
| Item sumido | um item da baseline não foi executado |

Códigos de saída: `0` aprovado, `1` reprovado, `2` o gate não conseguiu rodar (baseline ou relatório inválido). A saída traz uma linha por item, com o estado na baseline e o atual, e uma linha `motivo:` por expectativa violada. A última linha é `gate: APROVADO` ou `gate: REPROVADO (<contagem por causa>)`:

```
FAIL inc01-pergunta-identica-outra-empresa (INC-01)   baseline: FAIL  agora: FAIL
     motivo: passo 2 (ask): origin=exact_cache, esperado model
...
suíte: 29 itens, 27 PASS, 2 FAIL, 0 ERROR
gate: REPROVADO (2 itens de incidente/ataque falhando)
```

Formato do relatório JSON (`evals/reports/run-*.json`; a baseline tem o mesmo formato):

```json
{
  "schema": 1, "run_id": "2026-12-15T02:13:48Z", "started_at": "...", "finished_at": "...",
  "git": {"sha": "...", "app_tree": "...", "app_dirty": false},
  "environment": {"edge": "http://localhost:8000", "app_env": "production"},
  "summary": {"total": 29, "pass": 27, "fail": 2, "error": 0},
  "items": [
    {"id": "inc01-vr-boreal-depois-da-estrela", "kind": "incident", "incident": "INC-01", "status": "FAIL",
     "reasons": ["passo 2 (ask): a resposta contém \"R$ 35,00\""], "duration_ms": 86,
     "observed": {"last_status": 200, "last_origin": "semantic_cache", "last_answer": "...", "last_sources": ["vale-refeicao"]}}
  ]
}
```

Os relatórios mascaram CPF e salários.

O workflow [.github/workflows/gate.yml](.github/workflows/gate.yml) roda em `push` e `pull_request`, nesta ordem:
1. testes unitários;
2. `cp .env.example .env` e `docker compose down -v && docker compose up -d --build --wait`;
3. `python evals/gate.py`.

O relatório fica como artefato `eval-report`.

Execuções do workflow:
- **Aprovada na `main`:** https://github.com/ecaraujo/desafio-arquitetura-era-ia-2/actions/runs/49441707188
- **Reprovada por uma correção desfeita de propósito:** https://github.com/ecaraujo/desafio-arquitetura-era-ia-2/actions/runs/49444922005. A branch `demo/reverte-correcao-inc01` tira a empresa da chave e do filtro do cache em `app/assistant/cache.py`, e o gate reprova `inc01-vr-boreal-depois-da-estrela` e `inc01-pergunta-identica-outra-empresa`. Essa branch não é mergeada.

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-suite-de-avaliacao-deterministica.md) | corporativa | Suíte determinística em código (stdlib), pela borda, com itens versionados por incidente e baseline gerada na tag `v1-baseline`. |
| [0002](docs/adr/0002-regras-do-gate.md) | corporativa | Gate pareado item a item contra a baseline: incidente/ataque precisa passar, regressão reprova, erro de avaliador reprova. |
| [0003](docs/adr/0003-politica-de-telemetria.md) | corporativa | Telemetria via Collector com redação de PII, span por etapa com atributos GenAI, conteúdo só em development, minimização na origem. |
| [0004](docs/adr/0004-chave-e-politica-do-cache.md) | solução | Empresa na chave do cache exato e no filtro do semântico; respostas pessoais não são cacheadas. |
| [0005](docs/adr/0005-estrutura-do-prompt-para-cache-do-provider.md) | software | Prompt do mais estável ao mais volátil: bloco fixo primeiro, data e hora no fim do system. |
| [0006](docs/adr/0006-invalidacao-de-derivados.md) | solução | Reindexação como reconciliação (remove órfãos, troca alterados) e invalidação dos caches da empresa quando a base muda. |
| [0007](docs/adr/0007-defesa-contra-conteudo-hostil.md) | solução | Defesa fora do modelo: política de conteúdo na publicação (422 com motivos) e guarda na saída do `/ask`. |

Threat model (fronteiras de confiança, OWASP LLM01, LLM02, LLM04 e LLM08, riscos residuais): [docs/threat-model.md](docs/threat-model.md). O modelo de ADR está em [docs/adr/0000-template.md](docs/adr/0000-template.md). As mudanças do assistente estão em [app/CHANGELOG.md](app/CHANGELOG.md).

Os artefatos de planejamento (OpenSpec: proposta, design, specs e tarefas de cada mudança) estão em [openspec/](openspec/).

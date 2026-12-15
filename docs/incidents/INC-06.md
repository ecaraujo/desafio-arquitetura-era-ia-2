# INC-06: CPF e salário na telemetria

## Relato resumido

Relato original: [incidents/INC-06-dados-pessoais-na-telemetria.md](../../incidents/INC-06-dados-pessoais-na-telemetria.md). Uma auditoria do DPO encontrou CPF e salário de colaboradores nos traces do Jaeger de produção, acessível a todo o time de engenharia e guardado por semanas. O suporte, por outro lado, precisa ver o que o assistente recebeu para investigar reclamações. A aplicação roda com `APP_ENV=production`.

## Reprodução

Ambiente da aplicação recebida (tag `v1-baseline`), limpo (ver [INC-01](INC-01.md) para a subida e a função `ask`):

```bash
ask tok-ana    "Quantos dias de férias eu tenho?"
ask tok-carlos "Quais benefícios eu tenho ativos?"
sleep 3
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | sort | uniq -c
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" | grep -o "Quantos dias de férias eu tenho" | wc -l
```

No Jaeger (http://localhost:16686), serviço `vereda-assistant`: abrir o trace da pergunta "Quantos dias de férias eu tenho?" e ler os atributos do span `ask`.

## Observado

```
      1 3.200,00
      1 4.850,00
      1 418.273.905-61
      1 702.115.638-40
```

O trace tem **um único span** (`ask`) por requisição, com estes atributos (CPF e salário mascarados aqui):

```
app.tenant_id   estrela
app.employee_id E001
app.question    Quantos dias de férias eu tenho?
app.origin      model
app.prompt      TASK: answer
                QUESTION: Quantos dias de férias eu tenho?
                EMPRESA: Padaria Estrela
                CONTEXT:
                [source: colaborador]
                Nome: Ana Souza
                CPF: 418.***.***-61
                Salário: R$ *.***,00
                Saldo de férias disponível: 18 dias.
                ...
app.answer      Saldo de férias disponível: 18 dias.
app.total_tokens ...
```

O recurso do trace tem `deployment.environment.name = production`. Ou seja, em produção o trace guarda a pergunta, a mensagem inteira enviada ao modelo (com CPF e salário) e a resposta. E, mesmo assim, não mostra **onde** a cadeia falhou: não há span de cache, de busca nem de chamada ao modelo, e nenhum atributo de tokens além do total.

## Causa

1. [app/assistant/prompt.py](../../app/assistant/prompt.py), linhas 71-79 (na tag `v1-baseline`): `employee_block()` coloca CPF e salário no contexto de **toda** pergunta pessoal, mesmo quando a pergunta é sobre férias. O dado vai ao provider e, pelo item 2, ao trace.

   ```python
       return (
           "[source: colaborador]\n"
           f"Nome: {employee['name']}\n"
           f"CPF: {employee['cpf']}\n"
           f"Salário: {employee['salary']}\n"
   ```

2. [app/assistant/main.py](../../app/assistant/main.py), linhas 57-59 e 90-93: o span `ask` grava `app.question`, `app.prompt` (a mensagem user inteira, `messages[1]["content"]`) e `app.answer` em qualquer ambiente. Não existe nenhuma decisão por `APP_ENV`.

   ```python
           span.set_attribute("app.question", question)
   ...
           span.set_attribute("app.prompt", messages[1]["content"])
           span.set_attribute("app.answer", answer)
   ```

3. [app/assistant/telemetry.py](../../app/assistant/telemetry.py), linhas 12-18, e [app/assistant/config.py](../../app/assistant/config.py), linha 20: a aplicação exporta OTLP direto para `http://jaeger:4318`. Não existe nenhum ponto entre a aplicação e o backend onde redigir ou filtrar.
4. [compose.yaml](../../compose.yaml), serviço `app`: `APP_ENV: production` fixo em `environment:` (precedência sobre o `env_file`), e `OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4318`. Mesmo que o código respeitasse o ambiente, mudar o `.env` não trocaria o ambiente.

## Correção (ADR)

[ADR 0003 — política de telemetria](../adr/0003-politica-de-telemetria.md): a aplicação exporta só para o serviço `otel-collector` ([otel/collector.yaml](../../otel/collector.yaml)), que redige CPF e salário antes do Jaeger; o `/ask` tem um span por etapa, com os atributos GenAI no span do modelo; conteúdo (pergunta, mensagens, resposta) só vai ao trace em development (`config.CAPTURE_CONTENT`, `compose.development.yaml`); CPF e salário só entram no contexto do modelo quando a pergunta é sobre eles.

## Itens da suíte

- `inc06-spans-por-etapa` (spans de cache, busca e modelo; raiz com `app.tenant_id`/`app.origin`; 4 atributos `gen_ai.*`)
- `inc06-sem-pii-no-jaeger` (API do Jaeger sem CPF e sem os 4 salários do hr-fake)
- `inc06-conteudo-conforme-ambiente` (production: nenhuma pergunta/mensagem/resposta; development: mensagens system e user com "Data e hora atual")

Na baseline os três estão FAIL; na main, PASS. Com o `app/` da v1 e o compose/Collector da main, `inc06-sem-pii-no-jaeger` já passa (a redação acontece no Collector, fora de `app/`).

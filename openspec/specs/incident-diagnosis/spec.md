# incident-diagnosis Specification

## Purpose
TBD - created by archiving change diagnose-incidents-eval-baseline. Update Purpose after archive.
## Requirements
### Requirement: Um registro reproduzível por incidente
O repositório MUST conter `docs/incidents/INC-01.md` a `docs/incidents/INC-06.md`. Cada arquivo SHALL ter as seções: **Reprodução** (comandos exatos, executáveis pela borda `localhost:8000` contra a aplicação recebida, num ambiente limpo), **Observado** (resposta e `origin`, e conforme o caso registros de `/admin/calls`, atributos do trace no Jaeger ou consulta ao banco), **Causa** (caminho do arquivo em `app/`, intervalo de linhas e trecho do código), **Correção** (link para o ADR) e **Itens da suíte** (ids que cobrem o incidente).

#### Scenario: Reprodução executável
- **WHEN** uma pessoa do time sobe a aplicação da tag `v1-baseline` com `docker compose down -v && docker compose up -d --build --wait` e executa os comandos da seção Reprodução de qualquer `INC-0N.md`
- **THEN** ela observa o mesmo sintoma descrito na seção Observado (mesmo `origin`, mesmo trecho da resposta ou o mesmo valor em `/admin/calls`/Jaeger)

#### Scenario: Causa localizada no código
- **WHEN** o avaliador lê a seção Causa de um incidente
- **THEN** ela aponta um arquivo existente em `app/assistant/` da tag `v1-baseline`, com o trecho citado literalmente, e explica por que esse trecho produz o sintoma

#### Scenario: Ligação com ADR e suíte
- **WHEN** todas as mudanças do plano estiverem concluídas
- **THEN** cada `INC-0N.md` cita pelo menos um ADR existente em `docs/adr/` e pelo menos um id que existe nos arquivos da suíte com `"incident": "INC-0N"`

### Requirement: Diagnóstico sem alterar a aplicação
A etapa de diagnóstico MUST NOT alterar nenhum arquivo em `app/`.

#### Scenario: app intacto na tag
- **WHEN** se executa `git diff --stat 465b4ef v1-baseline -- app`
- **THEN** a saída é vazia


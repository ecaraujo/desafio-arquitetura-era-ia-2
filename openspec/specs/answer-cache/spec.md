# answer-cache Specification

## Purpose
TBD - created by archiving change answer-cache-isolation. Update Purpose after archive.
## Requirements
### Requirement: Cache isolado por empresa
Uma resposta gerada para uma empresa MUST NOT ser servida a outra empresa, nem pelo cache exato nem pelo semântico. A chave do cache exato MUST incluir o tenant, e a busca no cache semântico MUST filtrar pelo tenant.

#### Scenario: Pergunta parecida em outra empresa
- **WHEN** `tok-ana` pergunta "Qual o valor do vale-refeição?" e em seguida `tok-bruno` pergunta "qual é o valor do vale-refeição?"
- **THEN** a resposta do Bruno não contém "R$ 35,00", não cita o documento `vale-refeicao` e não tem `origin` de cache

#### Scenario: Pergunta idêntica em outra empresa
- **WHEN** um colaborador da Estrela e depois um da Boreal fazem exatamente a mesma pergunta de política
- **THEN** a resposta para a Boreal tem `origin: model`

### Requirement: Cache continua valendo dentro da empresa
A mesma pergunta de política, feita por outro colaborador da mesma empresa, MUST ser servida do cache sem nova chamada `answer` ao provider.

#### Scenario: Reaproveitamento na Estrela
- **WHEN** `tok-ana` pergunta "Qual o valor do vale-refeição?" e em seguida `tok-carlos` faz a mesma pergunta
- **THEN** a resposta do Carlos contém "R$ 35,00", tem `origin` `exact_cache` ou `semantic_cache`, e `GET localhost:8090/admin/calls` não registra nova chamada `answer` depois da pergunta do Carlos

### Requirement: Respostas pessoais não são reaproveitadas
Respostas a perguntas sobre a situação do próprio colaborador MUST NOT ser lidas nem gravadas em nenhum cache de respostas, e MUST refletir o estado atual do hr-fake.

#### Scenario: Saldo de cada colaborador
- **WHEN** `tok-ana` e depois `tok-carlos` perguntam "Quantos dias de férias eu tenho?"
- **THEN** a Ana recebe "18 dias", o Carlos recebe "7 dias", e a resposta do Carlos não contém "18 dias"

#### Scenario: Saldo atualizado no hr-fake
- **WHEN** o RH altera o saldo do Carlos para 5 com `PATCH localhost:8091/admin/tenants/estrela/employees/E002` e o Carlos pergunta de novo
- **THEN** a resposta contém "5 dias" e tem `origin: model`


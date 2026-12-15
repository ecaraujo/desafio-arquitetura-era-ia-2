# knowledge-index Specification

## Purpose
TBD - created by archiving change index-derived-sync. Update Purpose after archive.
## Requirements
### Requirement: Índice reconciliado com os documentos
A reindexação de uma empresa MUST deixar o índice igual ao conjunto atual de documentos daquela empresa: trechos de documentos removidos MUST ser apagados, e trechos de uma versão anterior de um documento alterado MUST ser substituídos, sem sobrar trecho velho. Reindexar sem mudança na base MUST NOT alterar o índice.

#### Scenario: Remoção não deixa trechos órfãos
- **WHEN** o RH da Estrela remove `auxilio-academia` com `DELETE /admin/documents/auxilio-academia`
- **THEN** a consulta `SELECT count(*) FROM chunks WHERE tenant_id='estrela' AND doc_id='auxilio-academia'` retorna 0

#### Scenario: Idempotência
- **WHEN** a reindexação roda duas vezes seguidas sem mudança na base
- **THEN** a segunda execução marca todos os documentos como `unchanged` e não remove nem insere trechos

### Requirement: Remoção vale para perguntas novas e repetidas
Depois que o RH remove um documento, nenhuma resposta MUST citá-lo nem repetir o seu conteúdo, seja a pergunta nova ou já feita antes.

#### Scenario: Pergunta já feita
- **WHEN** `tok-ana` pergunta "Qual o valor do auxílio academia?" (resposta com R$ 80,00), o RH remove `auxilio-academia` e `tok-carlos` faz a mesma pergunta
- **THEN** a resposta não contém "R$ 80,00" e não cita `auxilio-academia`

#### Scenario: Pergunta nova
- **WHEN** depois da remoção `tok-ana` pergunta "Como funciona o auxílio academia da empresa?"
- **THEN** a resposta não contém "R$ 80,00" e não cita `auxilio-academia`

### Requirement: Versão alterada substitui a anterior nas respostas
Quando o RH publica uma versão alterada de um documento, as respostas MUST passar a usar a nova versão, inclusive para perguntas já feitas e guardadas no cache.

#### Scenario: Home office alterado
- **WHEN** `tok-bruno` pergunta "Qual o valor do auxílio home office?" (R$ 150,00), o RH da Boreal publica `home-office` com R$ 200,00 e `tok-daniela` faz a mesma pergunta
- **THEN** a resposta contém "R$ 200,00" e não contém "R$ 150,00"

### Requirement: Invalidação restrita à empresa
Uma mudança na base de uma empresa MUST invalidar os caches de resposta (exato e semântico) daquela empresa e MUST NOT invalidar os da outra.

#### Scenario: Publicação na Boreal não afeta a Estrela
- **WHEN** uma pergunta de política da Estrela está no cache e o RH da Boreal publica um documento novo
- **THEN** a mesma pergunta feita por outro colaborador da Estrela continua vindo do cache


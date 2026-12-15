# prompt-assembly Specification

## Purpose
TBD - created by archiving change prompt-prefix-caching. Update Purpose after archive.
## Requirements
### Requirement: Prefixo estável para o cache do provider
As mensagens enviadas ao modelo MUST começar por um bloco fixo, idêntico byte a byte em toda chamada, com pelo menos 1.024 tokens na contagem do provider. Nenhum valor que varia por chamada, empresa ou colaborador MUST aparecer antes do fim desse bloco.

#### Scenario: Duas perguntas seguidas que chegam ao modelo
- **WHEN** o provider é resetado (`POST localhost:8090/admin/reset`) e `tok-daniela` pergunta "Qual a operadora do plano de saúde?" e depois "As férias coletivas são descontadas do saldo?"
- **THEN** em `GET localhost:8090/admin/calls?last=10`, a chamada `answer` mais recente tem `cached_tokens` maior ou igual a 1024

### Requirement: Data e hora atuais em toda chamada
Toda chamada ao modelo MUST incluir a data e a hora atuais (feature de 12/08), depois do bloco fixo.

#### Scenario: Conferência no trace em development
- **WHEN** a aplicação roda em development e um colaborador faz uma pergunta que chega ao modelo
- **THEN** as mensagens registradas no span do modelo contêm a linha `Data e hora atual:` com a data e a hora da chamada


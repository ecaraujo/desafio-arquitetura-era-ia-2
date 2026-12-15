# delivery-docs Specification

## Purpose
TBD - created by archiving change decisions-readme-delivery. Update Purpose after archive.
## Requirements
### Requirement: README com as seções obrigatórias
O `README.md` MUST conter as seções Visão geral, Como rodar (subida em production e em development, suíte e gate, com os comandos exatos), Incidentes (um link para cada `docs/incidents/INC-0N.md` com uma linha de resumo), Observabilidade (spans e atributos de cada etapa, política de captura de conteúdo e onde a redação acontece), Gate e CI (regras, formato do relatório e os dois links de execução do workflow) e Mapa de decisões (tabela com cada ADR, seu nível e uma linha de resumo).

#### Scenario: Subida documentada
- **WHEN** alguém segue a seção Como rodar num clone limpo
- **THEN** `docker compose down -v && cp .env.example .env && docker compose up -d --build --wait` sobe tudo e `curl -s localhost:8000/health` retorna 200, sem passos manuais adicionais

#### Scenario: Links de execução
- **WHEN** o avaliador abre os dois links da seção Gate e CI
- **THEN** um mostra uma execução do workflow aprovada na `main`, e o outro uma execução reprovada num PR que desfaz uma correção de propósito

### Requirement: ADRs completos e coerentes com o código
`docs/adr/` MUST conter os ADRs mínimos do requisito 8 (chave e política do cache, invalidação de derivados, estrutura do prompt, defesa contra conteúdo hostil, política de telemetria, regras do gate), um arquivo por decisão, cada um com contexto, opções consideradas, decisão, consequências, evidência e a linha `Nível: corporativa|solução|software`. Os ADRs de incidente MUST citar o incidente e o item da suíte que comprova a decisão. O comportamento implementado MUST corresponder ao que cada ADR descreve.

#### Scenario: Rastreabilidade
- **WHEN** se lê o ADR de um incidente
- **THEN** ele cita o INC correspondente e pelo menos um id que existe na suíte e passa na main

#### Scenario: ADR bate com o código
- **WHEN** o ADR 0007 diz onde fica a defesa do INC-05
- **THEN** a política de conteúdo é chamada exatamente nesses pontos do código

### Requirement: Diretórios protegidos intactos
`provider-fake/`, `hr-fake/`, `edge/`, `incidents/` e `app/knowledge_base/` MUST permanecer idênticos aos do repositório base, e os itens originais de `evals/golden.jsonl` MUST continuar no arquivo e passar na main.

#### Scenario: Diff vazio
- **WHEN** se executa `git diff --stat 465b4ef -- provider-fake hr-fake edge incidents app/knowledge_base`
- **THEN** a saída é vazia

### Requirement: Roteiro do avaliador verificado
O roteiro do avaliador (passos 1 a 9 do enunciado) MUST produzir todos os efeitos indicados, num clone limpo do fork na `main`.

#### Scenario: Gate nas três rodadas
- **WHEN** se executa o passo 8 do roteiro (main; `app/` da v1-baseline; main com `docker compose stop app`)
- **THEN** o gate aprova, reprova listando os itens de incidente com o motivo e reprova por erro de avaliador, respectivamente


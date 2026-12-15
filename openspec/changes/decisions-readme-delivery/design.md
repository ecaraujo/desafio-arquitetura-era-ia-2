## Context

Ao chegar aqui: gate APROVADO localmente e no CI da main; ADRs 0001–0007 escritos nas mudanças anteriores; `docs/incidents/` com ADR e ids "a confirmar"; threat model escrito.

## Goals / Non-Goals

**Goals:** a entrega passa em todos os critérios de aceite do ENUNCIADO, conferidos um a um; README enxuto, que remete ao detalhe em `docs/`.

**Non-Goals:** novas funcionalidades; serviços extras no compose (cada um exigiria ADR).

## Decisions

### D1. Esqueleto do README
```
# Vereda RH — assistente com IA em produção, do incidente à arquitetura confiável
## Visão geral            (1–2 parágrafos)
## Como rodar
### Production (padrão)   docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
### Development           docker compose -f compose.yaml -f compose.development.yaml up -d --wait app
### Voltar para production docker compose up -d --wait app
### Suíte                 python evals/run.py
### Gate                  python evals/gate.py
### Testes unitários      python -m unittest discover -s tests -v
## Incidentes             6 linhas: [INC-0N](docs/incidents/INC-0N.md) — resumo
## Observabilidade        tabela de spans/atributos; política de captura; redação (app minimiza, Collector redige)
## Gate e CI              regras; formato do relatório; link da execução aprovada na main; link da execução reprovada (PR que reverte o INC-01)
## Mapa de decisões       tabela: ADR | Nível | Resumo
```
Observação no README: em PowerShell, os comandos de `curl` do roteiro exigem `curl.exe`; os comandos de compose e Python são idênticos.

### D2. PR de demonstração
- `git switch -c demo/reverte-correcao-inc01` → reverter em `app/assistant/cache.py` só o tenant na chave/filtro (o mínimo para reprovar os itens `inc01-*`) → commit "demo: desfaz a correção do INC-01 (não mergear)" → `git push -u origin demo/reverte-correcao-inc01` → `gh pr create --title "DEMO: desfaz a correção do INC-01 (não mergear)" --body "..."`.
- Esperar o workflow reprovar; copiar a URL da execução (`gh run list --branch demo/reverte-correcao-inc01 --workflow gate.yml`) para o README.
- Voltar para a `main`. O PR fica aberto e não é mergeado.

### D3. Checklist de consistência (ADR × código × suíte)
Para cada ADR: a decisão descrita está no arquivo/linha citado? O item de evidência existe na suíte e passa na main? Exemplo obrigatório: o ADR 0007 diz "publicação + saída", e `content_policy` é chamada em `publish_document` e no `/ask`.

## Risks / Trade-offs

- [Links de execução expiram/ficam privados] → o fork é público; usar URLs de `actions/runs/<id>`.
- [A verificação final acha regressão] → corrigir na origem, rodar o gate, atualizar o link "aprovado na main" com a execução mais recente.

## Open Questions

- O nome do usuário/fork no GitHub (necessário para os links): perguntar ao dono do fork se não estiver no `git remote -v`.

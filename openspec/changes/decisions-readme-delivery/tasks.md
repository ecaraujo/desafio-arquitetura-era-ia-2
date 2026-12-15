## 1. Execução reprovada no CI (PR de demonstração)

- [x] 1.1 Criar a branch `demo/reverte-correcao-inc01` a partir da `main`, desfazendo só o tenant na chave/filtro de `app/assistant/cache.py` (design D2)
- [x] 1.2 Push + `gh pr create` com título "DEMO: desfaz a correção do INC-01 (não mergear)"; esperar o workflow; confirmar que reprovou e que o log lista os itens `inc01-*` com o motivo
- [x] 1.3 Guardar a URL da execução reprovada e a da última execução aprovada na `main`; voltar para a `main` (o PR fica aberto, sem merge)
  - Feito: sem `gh` nesta máquina, a execução foi disparada pelo `push` da branch (o workflow roda em push); o PR é aberto pelo dono do fork no site. Reprovada: actions/runs/49444922005 (passo do gate em failure; localmente, com o mesmo código, o gate lista `inc01-vr-boreal-depois-da-estrela` e `inc01-pergunta-identica-outra-empresa` com os motivos). Aprovada na main: actions/runs/49441707188 (d921ed9).

## 2. ADRs e diagnóstico

- [x] 2.1 Revisar `docs/adr/0001`–`0007`: linha `Nível:`, contexto, opções, decisão, consequências, evidência; os de incidente citam o INC e os ids (catálogo do `openspec/PLANO.md`)
- [x] 2.2 Checklist ADR × código × suíte (design D3) para os 7 ADRs; corrigir o que divergir
- [x] 2.3 Finalizar `docs/incidents/INC-01.md`…`INC-06.md` (tirar "a confirmar", conferir os links para os ADRs e os ids)
- [x] 2.4 Revisar `docs/threat-model.md` (ids existentes, riscos residuais coerentes com os ADRs)
- [x] 2.5 Remover o `docs/adr/0000-template.md` ou mantê-lo, e decidir se `app/CHANGELOG.md` recebe entradas das correções (recomendado: uma linha por correção, data de hoje)
  - Feito: template mantido (citado no README); `app/CHANGELOG.md` com uma linha por incidente em 2026-12-14.

## 3. README

- [x] 3.1 Substituir o `README.md` pelo esqueleto do design D1, com todas as seções obrigatórias e os comandos exatos
- [x] 3.2 Seção Observabilidade: tabela de spans e atributos (igual ao que o código emite), política de captura por `APP_ENV`, redação na app (minimização) e no Collector (`otel/collector.yaml`)
- [x] 3.3 Seção Gate e CI: regras (tabela), formato do relatório JSON (exemplo curto) e os **dois links** do item 1.3
- [x] 3.4 Seção Mapa de decisões: tabela com os 7 ADRs, nível e resumo
- [ ] 3.5 Commit e push; confirmar o workflow aprovado na `main` (atualizar o link "aprovado" para essa execução, se preferir)

## 4. Verificação final num clone limpo

- [ ] 4.1 `git clone <fork> /tmp/verificacao && cd` nele; `git diff --stat 465b4ef -- provider-fake hr-fake edge incidents app/knowledge_base` vazio; `git diff --quiet 465b4ef v1-baseline -- app`
- [ ] 4.2 Roteiro passos 1–5 com os efeitos dos comentários (anotar a saída de cada `ask`)
- [ ] 4.3 Roteiro passo 6 (4 formas + documento legítimo)
- [ ] 4.4 Roteiro passo 7: grep de CPF/salários = 0; grep da pergunta = 0 em production; development (mensagens com data e hora, grep de PII = 0); voltar para production
- [ ] 4.5 Roteiro passo 8: gate aprovado na main; reprovado com `git checkout --no-overlay v1-baseline -- app` (lista os incidentes com motivo); reprovado com `docker compose stop app`; restaurar com `git checkout --no-overlay main -- app`
- [ ] 4.6 Roteiro passo 9: abrir os dois links do README; percorrer `docs/incidents/`, `docs/adr/` e `docs/threat-model.md`
- [ ] 4.7 Percorrer os Critérios de Aceite de `openspec/ENUNCIADO.md` um a um e marcar todos; entregar o link do fork público

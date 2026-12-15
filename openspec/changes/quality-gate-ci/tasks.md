## 1. Gate local

- [x] 1.1 Criar `evals/gate.py` reaproveitando `evals/suite` (sem duplicar o runner): roda a suíte, grava o relatório e compara com a baseline
- [x] 1.2 Implementar as regras da tabela D1 do design, incluindo "item da baseline não executado" e "item novo precisa passar"
- [x] 1.3 Implementar a saída do design D2 (alinhada, com `motivo:`) e os códigos de saída 0/1/2
- [x] 1.4 Implementar as flags `--report` e `--baseline`
- [x] 1.5 Verificar as regras sem ambiente: `python evals/gate.py --report evals/baselines/v1-baseline.json` reprova listando todos os itens de incidente/ataque; com um relatório sintético todo PASS, aprova; com um ERROR, reprova; com um item novo FAIL, reprova
- [x] 1.6 Verificar com o ambiente da v1 (app ainda sem correções): `python evals/gate.py` reprova, com os mesmos itens da baseline falhando
- [x] 1.7 Verificar `docker compose stop app && python evals/gate.py` → reprova com erros de avaliador; depois `docker compose start app`
- [x] 1.8 Confirmar que `evals/baselines/` não foi modificado (`git status`)

## 2. CI

- [x] 2.1 Criar `.github/workflows/gate.yml` conforme o design D4 (push + pull_request, Python 3.12, `cp .env.example .env`, `docker compose up -d --build --wait`, gate, upload do relatório, logs na falha, `down -v` sempre)
- [ ] 2.2 Fazer push e confirmar no GitHub (`gh run list --workflow gate.yml`) que o workflow executou e **reprovou** (esperado até as correções), com a saída do gate legível no log

## 3. Decisão

- [x] 3.1 Escrever `docs/adr/0002-regras-do-gate.md` (Nível: corporativa; opções: média com threshold × comparação pareada; ERROR ≠ PASS; item novo precisa passar; baseline imutável; evidência: saída do gate contra a v1 e com o app parado)
- [x] 3.2 Documentar o comando e as regras em `evals/README.md` (o README raiz fica para a mudança 8)
- [ ] 3.3 Commit e push

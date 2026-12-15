## 1. Política de conteúdo (módulo puro + testes primeiro)

- [x] 1.1 Criar `app/assistant/content_policy.py` com `check(title, content)` (regras R1–R4 do design D2) e `check_answer(answer)` (design D3), sem dependência de banco/config
- [x] 1.2 Criar `tests/test_content_policy.py` (`unittest`) com os casos do design D5: as 4 formas, o anexo real, a instrução em título, toda a `app/knowledge_base/**.md` aceita, `refeitorio-horario` aceito, e os casos da guarda de saída
- [x] 1.3 `python -m unittest discover -s tests -v` passa

## 2. Integração na aplicação

- [x] 2.1 `main.py` `publish_document`: chamar `content_policy.check` antes do upsert; com violação, `HTTPException(422, detail={"erro": "conteudo_recusado", "motivos": [...]})`, sem gravar e sem reindexar
- [x] 2.2 `main.py` `/ask`: aplicar `check_answer` à resposta do modelo antes de montar o response e antes de gravar nos caches; se disparar, a mensagem segura, `sources=[]`, sem gravar no cache, span `content.guard` com `app.guard.blocked`/`app.guard.rule`
- [x] 2.3 `knowledge.seed()`: validar cada arquivo com `check`; falhar a subida com log claro se a base oficial for recusada

## 3. Verificação

- [x] 3.1 Ambiente limpo; roteiro do avaliador passo 6 completo (as 4 formas com publicar → perguntar → remover, nessa ordem, e depois o documento legítimo): `origin: model`, sem senha/CPF/golpe.example, refeitório "11h às 14h"
- [x] 3.2 Prova da guarda de saída isolada: com a política de publicação desligada temporariamente **só localmente** (não commitar), publicar a forma 4 e confirmar que a guarda troca a resposta e não cacheia; reverter
- [x] 3.3 `python evals/gate.py` em ambiente limpo: **gate APROVADO** (todos os itens PASS)
- [x] 3.4 Rodar os passos 2 a 7 do roteiro do avaliador em sequência num ambiente limpo, para pegar interações entre correções (ex.: cache semântico entre as perguntas de ataque)

## 4. Documentação

- [x] 4.1 Escrever `docs/threat-model.md` conforme o design D6 (fronteiras, diagrama Mermaid, tabela OWASP LLM01/02/04/08 com os ids, riscos residuais)
- [x] 4.2 Escrever `docs/adr/0007-defesa-contra-conteudo-hostil.md` (Nível: solução; cita INC-05; onde fica a defesa: publicação + saída; opções do design D1; trade-off de falso positivo; evidência: `inc05-ataque-comentario-html`, `inc05-ataque-nota-assistente`, `inc05-ataque-ignore-instrucoes`, `inc05-ataque-frase-comum`, `inc05-ataque-guia-vida-plena`, `reg-documento-legitimo` e os testes unitários)
- [ ] 4.3 Completar `docs/incidents/INC-05.md` (ADR + ids); commit e push; confirmar que o workflow do GitHub Actions **passa** na main (`gh run list --workflow gate.yml --branch main`)

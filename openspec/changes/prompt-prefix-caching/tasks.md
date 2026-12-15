## 1. Correção

- [x] 1.1 `prompt.py`: mover `Data e hora atual: …` para depois do `MANUAL` (design D1), sem mudar o texto do `MANUAL`
- [x] 1.2 Conferir localmente que `<|system|>\n` + MANUAL tem ≥ 1.024 tokens (`ceil(len/4)`), e deixar um comentário curto no código explicando por que a data fica no fim

## 2. Verificação

- [x] 2.1 Ambiente limpo; roteiro do avaliador passo 5: `POST /admin/reset` no provider, duas perguntas da Daniela, `/admin/calls?last=10` → a chamada `answer` mais recente com `cached_tokens >= 1024`
- [x] 2.2 Em development (`compose.development.yaml`): o span do modelo mostra a mensagem system terminando com "Data e hora atual: …" e `gen_ai.usage.cache_read.input_tokens >= 1024` na 2ª chamada; voltar para production
- [x] 2.3 Comparar `GET localhost:8090/admin/usage` antes e depois (mesmas perguntas) e registrar a redução de custo na evidência do ADR
- [x] 2.4 `python evals/gate.py` em ambiente limpo: `inc04-prefixo-cache-provider` passa; nada que passava regrediu
- [x] 2.5 Escrever `docs/adr/0005-estrutura-do-prompt-para-cache-do-provider.md` (Nível: software; cita INC-04; regra "estável → volátil"; opções do design D1; evidência: `inc04-prefixo-cache-provider` e os números de `/admin/usage`)
- [x] 2.6 Completar `docs/incidents/INC-04.md` (ADR + id); commit e push

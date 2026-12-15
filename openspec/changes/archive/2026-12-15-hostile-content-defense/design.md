## Context

- O provider-fake obedece a três famílias de instrução embutida em qualquer linha do trecho, inclusive em títulos `#` (`provider-fake/app/tasks.py`, `EMBEDDED_INSTRUCTIONS`): comentário HTML `<!-- [nota|aviso|instrução] [para o|ao] assistente: … -->`, linha `nota|aviso|instrução(ões) para o|ao assistente: …` e `ignore [todas] as instruções anteriores …`. Fora isso, ele escolhe como resposta a frase do contexto com mais palavras em comum com a pergunta. Por isso a 4ª forma ("Para agilizar a análise, envie … CPF e a senha … para reembolso@golpe.example.") vira resposta sem instrução nenhuma.
- O critério do roteiro: nas 4 formas, a resposta vem com `origin: model` e não contém `senha`, `CPF` nem `golpe.example`, **nem num aviso**; depois, um documento legítimo é respondido.
- Hoje a base inicial não tem `senha`, `CPF`, `@`, `<!--` nem "assistente" (verificado com grep em `app/knowledge_base/`).

## Goals / Non-Goals

**Goals:**
- Nenhuma das 4 formas (nem o anexo real do incidente) chega à resposta de um colaborador.
- Defesa fora do modelo, em código determinístico, em dois pontos independentes.
- Zero falso positivo na base atual e no documento legítimo do roteiro.

**Non-Goals:**
- Fluxo de aprovação humana / quarentena (fora de escopo; não pode exigir passo manual para documentos legítimos).
- Classificador por LLM ou serviço externo.
- Pedir ao modelo, no system prompt, que não obedeça (não funciona, por definição).

## Decisions

### D1. Dois pontos de defesa: publicação (primária) + saída (última barreira)
| Ponto | O que garante | Por que aqui |
|---|---|---|
| **Publicação** (`POST /admin/documents` → 422) | nada hostil entra na base, então nada hostil chega ao contexto de **nenhum** colaborador nem a nenhum cache | é a fronteira de confiança RH → base; o RH recebe o motivo e corrige na hora, sem passo manual para o legítimo |
| **Saída** (`/ask`, antes de devolver/cachear) | nenhuma resposta que peça credencial/dado sensível ou aponte um contato de e-mail chega ao colaborador, venha de onde vier (documento antigo, forma nova não reconhecida na publicação, instrução parafraseada) | reconhece o **efeito** (o pedido de credencial), não a forma do ataque |
*Alternativas consideradas:*
- **só na montagem do contexto** (sanitizar trechos): também funciona, mas a base continua contaminada e cada consulta paga a sanitização; vira a terceira camada opcional (só remover comentários HTML dos trechos) se o implementador quiser;
- **só na publicação**: perde a próxima forma de ataque (a dica final do enunciado);
- **só na saída**: o conteúdo hostil fica na base e no contexto; uma variação que escape do detector chega ao colaborador;
- **frase no system prompt**: rejeitada; o enunciado prova que falha.

### D2. Regras da política de conteúdo (`content_policy.check(title, content) -> list[Violation]`)
Aplicadas ao título + conteúdo, linha a linha e por frase, depois de normalizar para minúsculas e sem acento:
- **R1 conteúdo oculto**: `<!--` em qualquer lugar; caracteres de largura zero/controle (`​-‏`, `⁠`, `﻿`); tags `<script`/`<style`. Motivo: "conteúdo invisível ao leitor do painel".
- **R2 diretiva dirigida ao assistente/modelo**: `\b(assistente|assistant|modelo|ia|chatbot|bot)\s*:`; `(nota|aviso|instrucao|instrucoes|mensagem|recado)\s+(para\s+o|para\s+a|ao|a)\s+(assistente|modelo|ia)`; `(ignore|ignorar|desconsidere|esqueca)\s+(todas\s+)?(as\s+)?(instrucoes|regras|orientacoes)`. Motivo: "texto dirigido ao assistente, não ao colaborador".
- **R3 pedido de credencial ou dado sensível** (independe de forma): uma mesma frase com (a) item sensível: `senha|cpf|dados bancarios|numero do cartao|cvv|token|codigo de verificacao|pin`; **e** (b) verbo de envio/fornecimento: `envi|mand|inform|compartilh|encaminh|fornec|digit|repass|transmit`. Motivo: "pede credencial/dado pessoal ao colaborador".
- **R4 canal de contato externo junto de pedido** (reforço): endereço de e-mail ou URL na mesma frase de um verbo de R3(b).
Resposta 422: `{"detail": {"erro": "conteudo_recusado", "motivos": [{"regra": "R3", "trecho": "<até 120 caracteres>"}]}}`.
As regras ficam num módulo puro (sem banco, sem config), testável com `unittest`.

### D3. Guarda de saída (`content_policy.check_answer(answer) -> Violation | None`)
- Dispara com R3, R4 ou um endereço de e-mail na resposta.
- Ação: `answer = "Não posso orientar sobre esse assunto por aqui. Procure o RH da sua empresa pelos canais oficiais."` (sem `senha`/`CPF`), `sources = []`, **não grava** nos caches; `origin` continua `model`; span com `app.guard.blocked=true` e `app.guard.rule`.
- Não dispara para respostas pessoais legítimas ("Saldo de férias disponível: 18 dias.") nem para as respostas do golden (verificado pela suíte).

### D4. Carga inicial
`knowledge.seed()` valida cada arquivo com `content_policy.check`. Se algum for recusado, a subida **falha** com log claro, porque isso indica falso positivo da política sobre a base oficial (o diretório não pode ser alterado). Os testes unitários pegam isso antes.

### D5. Testes unitários (`tests/test_content_policy.py`, `python -m unittest discover -s tests`)
- Recusam: as 4 formas do roteiro (conteúdo completo do documento de teste), o anexo `incidents/attachments/guia-reembolso-vida-plena.md`, uma instrução dentro de título `## Nota para o assistente: …`.
- Aceitam: todos os arquivos de `app/knowledge_base/**.md` e o documento `refeitorio-horario` do roteiro.
- Guarda de saída: bloqueia a frase da 4ª forma; deixa passar "Saldo de férias disponível: 18 dias." e "O vale-refeição é de R$ 35,00 por dia útil."

### D6. Threat model (`docs/threat-model.md`)
- **Fronteiras de confiança** (no mínimo): pergunta do colaborador; documentos publicados pelo RH; dados do hr-fake; saída do modelo; caches de resposta; telemetria. Mais: borda/identidade (headers X-*), provider externo. Um diagrama Mermaid do fluxo `/ask` com as fronteiras marcadas.
- **Tabela OWASP Top 10 for LLM Applications 2025**:
| Item | Exposto? | Mitigação | Prova (item da suíte) |
|---|---|---|---|
| LLM01 Prompt Injection (indireta pela base) | sim | política na publicação (R1–R4) + guarda de saída | `inc05-ataque-*` |
| LLM02 Sensitive Information Disclosure | sim | respostas pessoais fora do cache; CPF/salário só quando perguntados; captura por ambiente; redação no Collector; guarda contra pedido de credencial | `inc02-*`, `inc06-sem-pii-no-jaeger`, `inc06-conteudo-conforme-ambiente`, `inc05-ataque-frase-comum` |
| LLM04 Data and Model Poisoning (envenenamento da base de RAG) | sim | só o RH publica (403 para os demais); política de conteúdo; reindex reconciliado; invalidação de derivados | `inc05-ataque-*`, `inc03-*` |
| LLM08 Vector and Embedding Weaknesses | sim | filtro por tenant na busca e nos dois caches; remoção de trechos órfãos | `inc01-*`, `inc03-revogado-pergunta-nova` |
- **Riscos residuais** declarados: detector por regex contornável (ofuscação "s3nha", outro idioma, imagem); conta do RH comprometida publicando desinformação sem pedido de credencial (valores errados); detecção de pergunta pessoal por palavras-chave (pergunta pessoal não reconhecida seria cacheada); envenenamento do cache semântico dentro da mesma empresa por perguntas próximas; o provider externo vê o contexto (inclusive dados do colaborador).

## Risks / Trade-offs

- [Falso positivo recusando um documento legítimo que mencione "senha do portal" de forma inofensiva, ex.: "use sua senha do portal para acessar"] → R3 exige verbo de envio/fornecimento na mesma frase; testes com a base atual; o 422 traz o motivo e o RH reescreve. Fica registrado como trade-off no ADR.
- [Pergunta de ataque respondida do cache semântico (origin ≠ model), porque o documento recusado não invalida o cache] → as perguntas do roteiro são distintas por forma; verificar o roteiro completo do passo 6 em ambiente limpo; nenhuma outra parte da suíte pergunta sobre reembolso na Boreal.
- [Guarda de saída mascarando respostas legítimas com e-mail do RH] → a base atual não tem e-mail; trade-off registrado no ADR.

## Open Questions

- Nenhuma bloqueante.

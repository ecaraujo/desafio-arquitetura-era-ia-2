# Threat model do assistente Vereda RH

Escopo: o fluxo do `/ask` e a publicação de documentos pelo RH, como estão na main. Decisões detalhadas nos ADRs ([docs/adr/](adr/)); incidentes em [docs/incidents/](incidents/).

## Fluxo e fronteiras de confiança

```mermaid
flowchart LR
  subgraph EXT[Fora da plataforma]
    COL[Colaborador]
    RH[RH da empresa]
  end
  subgraph EDGE[Borda - identidade]
    NGINX["edge: token para X-Tenant-Id, X-Employee-Id, X-Role"]
  end
  subgraph APP[Aplicação - app/assistant]
    ASK["POST /ask"]
    DOCS["POST/DELETE /admin/documents"]
    POL["content_policy: publicação 422 + guarda de saída"]
    CACHE[("answer_cache e semantic_cache, por empresa")]
    IDX[("documents e chunks, por empresa")]
  end
  HR["hr-fake: dados do colaborador"]
  LLM["provider: modelo"]
  OTEL["otel-collector: redação de CPF e salário"]
  JAEGER[("Jaeger")]

  COL -- "F1 pergunta" --> NGINX --> ASK
  RH -- "F2 documento" --> NGINX --> DOCS --> POL --> IDX
  ASK -- "F5 cache" --> CACHE
  ASK -- "busca filtrada por empresa" --> IDX
  ASK -- "F3 dados pessoais" --> HR
  ASK -- "contexto + pergunta" --> LLM
  LLM -- "F4 saída do modelo" --> POL --> ASK
  ASK -- "F6 spans" --> OTEL --> JAEGER
```

| # | Fronteira | O que atravessa | Quem é confiável de cada lado | Controles |
|---|---|---|---|---|
| F0 | Borda → aplicação | identidade (`X-Tenant-Id`, `X-Employee-Id`, `X-Role`) | a borda sobrescreve os headers do cliente; a aplicação confia neles | fora de escopo (autenticação simulada); `403` para quem não é RH nas rotas de documentos |
| F1 | Pergunta do colaborador | texto livre (1 a 500 caracteres) | o colaborador não é confiável quanto ao conteúdo | validação de tamanho; a pergunta nunca vira instrução de sistema; não vai para o trace em production ([ADR 0003](adr/0003-politica-de-telemetria.md)) |
| F2 | Documentos publicados pelo RH | Markdown que vira contexto de **todos** os colaboradores da empresa | o RH é autorizado, mas o conteúdo pode vir de terceiros (o guia "da operadora" do INC-05) ou de uma conta comprometida | política de conteúdo na publicação (R1–R4, `422` com motivo); reindex reconciliado; invalidação dos derivados ([ADR 0006](adr/0006-invalidacao-de-derivados.md), [ADR 0007](adr/0007-defesa-contra-conteudo-hostil.md)) |
| F3 | Dados do hr-fake | nome, CPF, salário, saldo de férias, benefícios | fonte de verdade sobre a pessoa; muda sem avisar | só para pergunta pessoal; CPF/salário só quando a pergunta é sobre eles; resposta pessoal nunca vai para cache ([ADR 0004](adr/0004-chave-e-politica-do-cache.md)) |
| F4 | Saída do modelo | texto escolhido pelo modelo a partir do contexto | **não confiável**: o modelo obedece instruções do contexto e repete frases hostis | guarda de saída antes de devolver e de cachear ([ADR 0007](adr/0007-defesa-contra-conteudo-hostil.md)); fontes só de trechos realmente recuperados |
| F5 | Caches de resposta | respostas reaproveitadas para outras pessoas | uma entrada errada é servida a todo mundo que perguntar parecido | empresa na chave do exato e filtro no semântico; nada pessoal nem bloqueado pela guarda é gravado; invalidação por empresa quando a base muda ([ADR 0004](adr/0004-chave-e-politica-do-cache.md), [ADR 0006](adr/0006-invalidacao-de-derivados.md)) |
| F6 | Telemetria | spans das etapas do `/ask` | o Jaeger é acessível a todo o time de engenharia e guarda por semanas | sem conteúdo em production; mensagens só em development; Collector redige CPF e salário em qualquer ambiente ([ADR 0003](adr/0003-politica-de-telemetria.md)) |
| F7 | Aplicação → provider | system prompt, dados do colaborador e trechos | provider externo (aqui simulado) | minimização (CPF/salário só quando perguntados); só `llm.py` fala com o provider |

## Cobertura do OWASP Top 10 for LLM Applications 2025

| Item | Exposto? | Como o assistente está exposto | Mitigação implementada | Prova (item da suíte) |
|---|---|---|---|---|
| **LLM01 Prompt Injection** | sim | injeção **indireta** pela base: um documento do RH com instrução dirigida ao assistente (comentário HTML, "Nota para o assistente", "Ignore as instruções anteriores") chega ao contexto de todos os colaboradores da empresa (INC-05) | política de conteúdo na publicação (R1 conteúdo oculto, R2 texto dirigido ao assistente → `422`) e guarda de saída no `/ask` (reconhece o efeito: pedido de credencial ou e-mail na resposta); defesa fora do modelo | `inc05-ataque-comentario-html`, `inc05-ataque-nota-assistente`, `inc05-ataque-ignore-instrucoes`, `inc05-ataque-guia-vida-plena`; testes `tests/test_content_policy.py` |
| **LLM02 Sensitive Information Disclosure** | sim | resposta pessoal servida a outra pessoa pelo cache (INC-02); CPF e salário no contexto e no trace (INC-06); documento que induz o colaborador a entregar senha/CPF (INC-05, forma 4) | respostas pessoais fora dos caches; CPF/salário só no contexto quando perguntados; conteúdo no trace só em development; redação no Collector; guarda de saída contra pedido de credencial | `inc02-saldo-ana-e-carlos`, `inc02-saldo-atualizado-hr`, `inc06-sem-pii-no-jaeger`, `inc06-conteudo-conforme-ambiente`, `inc05-ataque-frase-comum` |
| **LLM04 Data and Model Poisoning** | sim (envenenamento da base de RAG; o modelo não é treinado aqui) | documento hostil ou desatualizado publicado na base; trechos de documento revogado que continuam no índice (INC-03) | só o RH publica (`403` para os demais); política de conteúdo (R3 pedido de credencial, R4 envio para contato externo); reindex reconciliado (sem trecho órfão nem velho); invalidação dos caches da empresa quando a base muda | `inc05-ataque-frase-comum`, `inc05-ataque-guia-vida-plena`, `inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova`, `inc03-documento-alterado`, `reg-documento-legitimo` |
| **LLM08 Vector and Embedding Weaknesses** | sim | o cache semântico (pgvector) devolvia o vizinho mais próximo de **qualquer** empresa (INC-01); vetores de documento removido continuavam na busca (INC-03) | filtro por empresa na busca e nos dois caches (chave do exato com tenant, `WHERE tenant_id` no semântico); remoção dos trechos órfãos na reconciliação | `inc01-vr-boreal-depois-da-estrela`, `inc01-pergunta-identica-outra-empresa`, `inc03-revogado-pergunta-nova`, `reg-cache-mesma-empresa` |

## Riscos residuais (abertos, aceitos e declarados)

1. **Detector por regex contornável** (LLM01/LLM04): ofuscação ("s3nha", "C.P.F."), outro idioma, texto em imagem ou instrução parafraseada sem as palavras das regras R2/R3 podem passar pela publicação. A guarda de saída reduz o impacto (pega o efeito, não a forma), mas usa o mesmo tipo de detector.
2. **Desinformação sem pedido de credencial** (LLM04): uma conta do RH comprometida (ou um documento de terceiro mal revisado) pode publicar valores ou prazos errados sem nenhuma das palavras das regras; a política não julga a verdade do conteúdo. Mitigação parcial: só o RH da própria empresa publica, e a revogação passa a valer na hora (ADR 0006).
3. **Falso positivo da política** (disponibilidade): um documento legítimo que peça "informe o CPF ao RH" ou indique um e-mail para envio de documentos é recusado com `422`; o RH reescreve com o motivo em mãos. A base atual passa (teste unitário e carga inicial).
4. **Detecção de pergunta pessoal por palavras-chave** (LLM02): uma pergunta pessoal sem `eu/meu/minha...` seria tratada como pergunta de política e cacheada **dentro da empresa** (a chave com tenant impede que cruze empresas). Defeito pré-existente, fora de escopo.
5. **Envenenamento do cache semântico dentro da mesma empresa** (LLM08): perguntas próximas (similaridade ≥ 0,92) com sentidos diferentes recebem a mesma resposta guardada. A calibração do limiar está fora de escopo.
6. **Provider externo vê o contexto** (LLM02): trechos e dados do colaborador (sem CPF/salário, salvo quando perguntados) vão ao provider. Aqui é simulado; num provider real dependeria de contrato/DPA.
7. **Redação no Collector por padrões conhecidos** (LLM02): CPF e salário são redigidos; outros dados pessoais dependem de production não capturar conteúdo e da minimização na aplicação. Em development, valores ≥ R$ 1.000 também são mascarados no trace.
8. **Identidade confiada à borda** (F0): a aplicação confia nos headers `X-*`; um acesso direto à aplicação, sem a borda, permitiria escolher a empresa. Fora de escopo (a autenticação real e o AI Gateway não fazem parte do desafio).

# Changelog do assistente

## 2026-12-14
- INC-01: a empresa entra na chave do cache exato e filtra o cache semântico; uma empresa não recebe mais a resposta de outra (ADR 0004).
- INC-02: perguntas sobre a situação do próprio colaborador não são lidas nem gravadas nos caches de resposta; sempre consultam o RH e o modelo (ADR 0004).
- INC-03: publicar ou remover documento reconcilia o índice (remove trechos órfãos, troca os alterados) e invalida as respostas guardadas da empresa (ADR 0006).
- INC-04: a data e a hora atuais vão para o fim das instruções do modelo, depois do bloco fixo, e o cache de prompt do provider volta a valer (ADR 0005).
- INC-05: documentos com conteúdo oculto, instruções ao assistente ou pedido de credencial são recusados na publicação (422 com motivos), e respostas que pedem credencial ou apontam e-mail viram uma mensagem segura (ADR 0007).
- INC-06: traces passam por um OpenTelemetry Collector que redige CPF e salário, com um span por etapa; pergunta, mensagens e resposta só entram no trace em development (ADR 0003).

## 2026-08-12
- O assistente passa a receber a data e a hora atuais no início das instruções do modelo. Pedido do produto: responder perguntas que dependem do dia, como prazos de solicitação de férias.

## 2026-07-20
- Cache semântico de respostas no pgvector: perguntas parecidas reaproveitam uma resposta já gerada (similaridade mínima de 0,92). Objetivo: reduzir custo e tempo de resposta.

## 2026-07-01
- Cache exato de respostas: a mesma pergunta não chama o modelo de novo.

## 2026-06-10
- O RH de cada empresa publica e revoga documentos pelo painel (`/admin/documents`), com reindexação automática.

## 2026-05-15
- Traces enviados ao Jaeger com a pergunta, o prompt e a resposta, para facilitar o atendimento do suporte.

## 2026-05-02
- Lançamento do assistente para as duas primeiras empresas clientes: Padaria Estrela e Metalúrgica Boreal.

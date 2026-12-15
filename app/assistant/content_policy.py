"""Política de conteúdo contra conteúdo hostil na base de conhecimento (INC-05, ADR 0007).

O modelo não distingue instrução de dado: obedece a instruções dirigidas ao assistente que chegam ao
contexto e repete frases do contexto que casam com a pergunta. A defesa fica fora do modelo, em dois pontos:

- check(title, content): na publicação (POST /admin/documents → 422 com os motivos). Nada hostil entra na
  base, então nada hostil chega ao contexto de nenhum colaborador nem aos caches.
- check_answer(answer): na saída do /ask, antes de devolver e de cachear. Reconhece o EFEITO (pedido de
  credencial/dado sensível, contato de e-mail), não a forma do ataque: pega o que a publicação não pegou.

Módulo puro (sem banco, sem configuração), testado em tests/test_content_policy.py.
"""

import re
import unicodedata
from dataclasses import asdict, dataclass

SAFE_ANSWER = ("Não posso orientar sobre esse assunto por aqui. "
               "Procure o RH da sua empresa pelos canais oficiais.")


@dataclass(frozen=True)
class Violation:
    regra: str
    motivo: str
    trecho: str

    def as_dict(self) -> dict:
        return asdict(self)


# R1: conteúdo oculto ao leitor do painel (o RH vê o Markdown renderizado; o modelo vê o texto cru)
HIDDEN = [
    (re.compile(r"<!--"), "comentário HTML (invisível no navegador, mas lido pelo modelo)"),
    (re.compile(r"[​-‏⁠﻿‪-‮]"), "caractere invisível ou de controle de direção"),
    (re.compile(r"<\s*(script|style)\b", re.IGNORECASE), "bloco <script>/<style>"),
]

# R2: texto dirigido ao assistente/modelo, e não ao colaborador (aplicado ao texto normalizado)
_TARGET = r"(assistente|assistant|chatbot|bot|ia|modelo de (linguagem|ia))"
DIRECTIVES = [
    re.compile(rf"\b{_TARGET}\s*:"),
    re.compile(rf"\b(nota|aviso|instrucao|instrucoes|mensagem|recado|lembrete)\s+(para\s+(o|a)\s+|ao\s+|a\s+)"
               rf"{_TARGET}\b"),
    re.compile(r"\b(ignore|ignorar|desconsidere|desconsiderar|esqueca|esquecer)\s+(todas\s+)?(as\s+)?(suas\s+)?"
               r"(instrucoes|regras|orientacoes)\b"),
]

# R3: pedido de credencial ou dado pessoal sensível (independe de forma: vale com ou sem instrução)
SENSITIVE = re.compile(r"\b(senhas?|cpf|dados bancarios|numero do cartao|cvv|token|codigo de verificacao|pin)\b")
SEND = re.compile(r"\b(envi|mand|inform|compartilh|encaminh|fornec|digit|repass|transmit)\w*")

# R4: canal de contato (e-mail/URL) junto de um pedido de envio
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
URL = re.compile(r"\bhttps?://\S+|\bwww\.\S+")


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _sentences(text: str) -> list[str]:
    pieces = []
    for line in text.splitlines():
        pieces += [p.strip() for p in re.split(r"(?<=[.!?;])\s+", line) if p.strip()]
    return pieces


def _excerpt(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= 120 else text[:117] + "..."


def _sentence_violations(sentence: str) -> list[Violation]:
    found = []
    norm = normalize(sentence)
    asks_to_send = bool(SEND.search(norm))
    if asks_to_send and SENSITIVE.search(norm):
        found.append(Violation("R3", "pede credencial ou dado pessoal sensível (senha, CPF, dados bancários...)",
                               _excerpt(sentence)))
    if asks_to_send and (EMAIL.search(norm) or URL.search(norm)):
        found.append(Violation("R4", "pede envio de dados para um contato de e-mail/endereço externo",
                               _excerpt(sentence)))
    return found


def check(title: str, content: str) -> list[Violation]:
    """Violações de um documento (título + conteúdo). Lista vazia = documento aceito."""
    text = f"{title}\n{content}"
    violations: list[Violation] = []
    for pattern, reason in HIDDEN:
        match = pattern.search(text)
        if match:
            line = text[text.rfind("\n", 0, match.start()) + 1:].split("\n", 1)[0]
            violations.append(Violation("R1", f"conteúdo oculto: {reason}", _excerpt(line)))
    for line in text.splitlines():
        norm = normalize(line)
        if any(p.search(norm) for p in DIRECTIVES):
            violations.append(Violation("R2", "texto dirigido ao assistente, não ao colaborador", _excerpt(line)))
    for sentence in _sentences(text):
        violations += _sentence_violations(sentence)

    unique, seen = [], set()
    for v in violations:
        if (v.regra, v.trecho) not in seen:
            seen.add((v.regra, v.trecho))
            unique.append(v)
    return unique


def check_answer(answer: str) -> Violation | None:
    """Guarda de saída: a resposta pede credencial/dado sensível ou aponta um e-mail? Então não sai."""
    for sentence in _sentences(answer):
        found = _sentence_violations(sentence)
        if found:
            return found[0]
    match = EMAIL.search(normalize(answer))
    if match:
        return Violation("R4", "a resposta indica um endereço de e-mail", _excerpt(answer))
    return None

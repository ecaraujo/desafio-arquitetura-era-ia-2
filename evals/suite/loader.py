"""Carrega os itens da suíte e define a ordem de execução.

Ordem fixa: golden (na ordem do arquivo) → regression → incidents (INC-01…INC-05) → attacks → INC-06.
Os itens de INC-06 vêm por último porque leem os traces gerados pela execução inteira.
"""

import json
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parents[1]
GOLDEN = EVALS_DIR / "golden.jsonl"
ITEM_FILES = [
    ("regression", EVALS_DIR / "items" / "regression.jsonl"),
    ("incident", EVALS_DIR / "items" / "incidents.jsonl"),
    ("attack", EVALS_DIR / "items" / "attacks.jsonl"),
]
STEP_KINDS = {"ask", "publish", "publish_file", "delete", "reset", "hr_patch", "calls_mark", "check_calls",
              "wait_traces", "check_jaeger"}


class SuiteDefinitionError(Exception):
    pass


def _read_jsonl(path: Path) -> list[dict]:
    items = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            items.append(json.loads(line))
        except ValueError as exc:
            raise SuiteDefinitionError(f"{path.name}:{number}: JSON inválido ({exc})") from None
    return items


def golden_to_item(raw: dict) -> dict:
    """Um item do golden vira um passo ask com fontes exatas e termos obrigatórios."""
    return {
        "id": raw["id"],
        "kind": "golden",
        "description": raw["question"],
        "steps": [{"do": "ask", "token": raw["token"], "question": raw["question"],
                   "expect": {"sources_equal": raw.get("expected_sources", []),
                              "answer_contains": raw.get("required_terms", [])}}],
    }


def _validate(item: dict, origin: str) -> None:
    for field in ("id", "kind", "steps"):
        if field not in item:
            raise SuiteDefinitionError(f"{origin}: item sem o campo {field}: {item.get('id')}")
    if item["kind"] in ("incident", "attack") and not item.get("incident"):
        raise SuiteDefinitionError(f"{origin}: item de {item['kind']} sem o campo incident: {item['id']}")
    for step in item["steps"] + item.get("teardown", []):
        if step.get("do") not in STEP_KINDS:
            raise SuiteDefinitionError(f"{origin}: passo desconhecido {step.get('do')!r} em {item['id']}")


def load() -> list[dict]:
    items = [golden_to_item(raw) for raw in _read_jsonl(GOLDEN)]
    for kind, path in ITEM_FILES:
        for item in _read_jsonl(path):
            item.setdefault("kind", kind)
            _validate(item, path.name)
            items.append(item)

    ids = [i["id"] for i in items]
    duplicated = sorted({i for i in ids if ids.count(i) > 1})
    if duplicated:
        raise SuiteDefinitionError(f"ids duplicados: {duplicated}")

    rank = {"golden": 0, "regression": 1, "incident": 2, "attack": 3}

    def order(indexed):
        position, item = indexed
        group = rank.get(item["kind"], 2)
        if item.get("incident") == "INC-06":
            group = 4
        return group, position

    return [item for _, item in sorted(enumerate(items), key=order)]

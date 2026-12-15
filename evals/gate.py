"""Gate de qualidade: roda a suíte e compara cada item com a baseline v1 (comparação pareada).

Uso:
  python evals/gate.py                         roda a suíte (ambiente recém-subido) e compara
  python evals/gate.py --report ARQUIVO        compara um relatório já gravado, sem rodar a suíte
  python evals/gate.py --baseline ARQUIVO      outra baseline (padrão: evals/baselines/v1-baseline.json)

Regras (docs/adr/0002-regras-do-gate.md). Um item reprova o gate quando:
  - o avaliador não executou (ERROR): ERROR nunca conta como aprovado;
  - é item de incidente ou de ataque e não passa agora;
  - passava na baseline e não passa agora (regressão);
  - não existe na baseline (item novo) e não passa agora;
  - existe na baseline e não foi executado agora.

Códigos de saída: 0 aprovado; 1 reprovado; 2 o gate não conseguiu rodar (baseline ou relatório inválidos,
exceção no runner). O gate nunca escreve em evals/baselines/.
"""

import argparse
import json
import sys
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVALS_DIR))

from suite import report as report_mod  # noqa: E402
from suite import runner  # noqa: E402

DEFAULT_BASELINE = EVALS_DIR / "baselines" / "v1-baseline.json"

# causas, na ordem em que aparecem no veredito
CAUSE_ERROR = "erro de avaliador"
CAUSE_INCIDENT = "item de incidente/ataque falhando"
CAUSE_REGRESSION = "regressão"
CAUSE_NEW = "item novo falhando"
CAUSE_MISSING = "item da baseline não executado"
CAUSES = [CAUSE_INCIDENT, CAUSE_REGRESSION, CAUSE_NEW, CAUSE_ERROR, CAUSE_MISSING]
PLURAL = {CAUSE_ERROR: "erros de avaliador", CAUSE_INCIDENT: "itens de incidente/ataque falhando",
          CAUSE_REGRESSION: "regressões", CAUSE_NEW: "itens novos falhando",
          CAUSE_MISSING: "itens da baseline não executados"}


class GateError(Exception):
    pass


def load_report(path: Path, what: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GateError(f"não consegui ler {what} {path}: {exc}") from None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise GateError(f"{what} {path} não tem a lista items")
    for item in data["items"]:
        if not isinstance(item, dict) or "id" not in item or item.get("status") not in ("PASS", "FAIL", "ERROR"):
            raise GateError(f"a {what} {path} tem um item inválido: {item!r:.120}")
    return data


def evaluate(current: dict, baseline: dict) -> list[dict]:
    """Aplica as regras a cada item. Devolve uma linha de decisão por item (atual + ausentes)."""
    base = {i["id"]: i for i in baseline["items"]}
    decisions = []
    seen = set()
    for item in current["items"]:
        seen.add(item["id"])
        before = base.get(item["id"])
        status = item["status"]
        critical = bool(item.get("incident")) or item.get("kind") in ("incident", "attack")
        cause, reasons = None, list(item.get("reasons") or [])
        if status == "ERROR":
            cause = CAUSE_ERROR
        elif status != "PASS" and critical:
            cause = CAUSE_INCIDENT
        elif status != "PASS" and before is not None and before["status"] == "PASS":
            cause = CAUSE_REGRESSION
            reasons = ["regressão: passava na baseline"] + reasons
        elif status != "PASS" and before is None:
            cause = CAUSE_NEW
            reasons = ["item novo precisa passar"] + reasons
        decisions.append({"id": item["id"], "incident": item.get("incident"), "baseline": before["status"]
                          if before else None, "now": status, "cause": cause, "reasons": reasons,
                          "new": before is None})
    for item_id, before in base.items():
        if item_id not in seen:
            decisions.append({"id": item_id, "incident": before.get("incident"), "baseline": before["status"],
                              "now": None, "cause": CAUSE_MISSING,
                              "reasons": ["item da baseline não foi executado"], "new": False})
    return decisions


def render(decisions: list[dict]) -> tuple[list[str], dict]:
    labels = [f"{d['id']} ({d['incident']})" if d.get("incident") else d["id"] for d in decisions]
    width = max((len(label) for label in labels), default=0) + 2
    lines, counts = [], {cause: 0 for cause in CAUSES}
    for decision, label in zip(decisions, labels):
        now = decision["now"] or "—"
        if decision["cause"] == CAUSE_ERROR:
            tag = "ERR"
        elif decision["cause"]:
            tag = "FAIL"
        elif decision["new"]:
            tag = "NEW"
        else:
            tag = "PASS" if now == "PASS" else "OK"
        lines.append(f"{tag:<4} {label:<{width}} baseline: {decision['baseline'] or '—':<5} agora: {now}")
        if decision["cause"]:
            counts[decision["cause"]] += 1
            for reason in decision["reasons"] or [decision["cause"]]:
                lines.append(f"     motivo: {reason}")
    return lines, counts


def verdict(counts: dict) -> tuple[bool, str]:
    failing = [(cause, n) for cause, n in counts.items() if n]
    if not failing:
        return True, "gate: APROVADO"
    parts = [f"{n} {PLURAL[cause] if n > 1 else cause}" for cause, n in failing]
    return False, f"gate: REPROVADO ({', '.join(parts)})"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Gate de qualidade pareado com a baseline v1")
    parser.add_argument("--report", type=Path, help="relatório já gravado (não roda a suíte)")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE, help="baseline para comparação")
    args = parser.parse_args()

    try:
        baseline = load_report(args.baseline, "a baseline")
        if args.report:
            current, report_path = load_report(args.report, "o relatório"), args.report
        else:
            print("gate: rodando a suíte (python evals/run.py) ...", flush=True)
            current = runner.run_suite()
            report_path = report_mod.write(current)
    except GateError as exc:
        print(f"gate: NÃO EXECUTOU ({exc})")
        return 2
    except Exception as exc:  # o runner quebrou: o gate não pode aprovar
        print(f"gate: NÃO EXECUTOU (a suíte quebrou: {type(exc).__name__}: {exc})")
        return 2

    lines, counts = render(evaluate(current, baseline))
    print("\n".join(lines))
    summary = current.get("summary", {})
    print(f"\nsuíte: {summary.get('total')} itens, {summary.get('pass')} PASS, {summary.get('fail')} FAIL, "
          f"{summary.get('error')} ERROR")
    print(f"relatório: {report_path}")
    print(f"baseline: {args.baseline}")
    ok, text = verdict(counts)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

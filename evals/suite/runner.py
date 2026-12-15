"""Executa a suíte inteira e devolve o relatório (usado por evals/run.py e evals/gate.py)."""

import time

from . import checks, client, loader, report, steps
from .client import EvaluatorError


def _run_item(item: dict, run: steps.RunContext) -> dict:
    ctx = steps.ItemContext(run)
    reasons: list[str] = []
    error: str | None = None
    started = time.monotonic()
    try:
        for number, step in enumerate(item["steps"], start=1):
            for reason in steps.run_step(step, ctx):
                reasons.append(f"passo {number} ({step['do']}): {reason}")
    except EvaluatorError as exc:
        error = f"avaliador não executou: {exc}"
    except Exception as exc:  # defeito no próprio avaliador também é ERROR, nunca PASS
        error = f"avaliador quebrou: {type(exc).__name__}: {exc}"

    for number, step in enumerate(item.get("teardown", []), start=1):
        try:
            for reason in steps.run_step(step, steps.ItemContext(run)):
                error = error or f"teardown {number} ({step['do']}): {reason}"
        except Exception as exc:
            error = error or f"teardown {number} ({step['do']}) não executou: {exc}"

    status = "ERROR" if error else "FAIL" if reasons else "PASS"
    result = {"id": item["id"], "kind": item["kind"]}
    if item.get("incident"):
        result["incident"] = item["incident"]
    result.update({
        "status": status,
        "reasons": [checks.mask_pii(r) for r in ([error] if error else []) + reasons],
        "duration_ms": round((time.monotonic() - started) * 1000),
        "observed": ctx.observed(),
    })
    return result


def _preflight() -> str | None:
    """Ambiente mínimo para a suíte: borda no ar e serviços simulados resetados."""
    try:
        status = client.health()
        if status != 200:
            return f"borda: GET /health respondeu HTTP {status}"
        client.reset("provider")
        client.reset("hr")
    except EvaluatorError as exc:
        return str(exc)
    return None


def run_suite(on_result=None) -> dict:
    """Roda todos os itens na ordem definida. on_result(result) é chamado a cada item (para imprimir)."""
    items = loader.load()
    run_id = report.now_iso()
    run = steps.RunContext()
    results = []

    problem = _preflight()
    for item in items:
        if problem:
            result = {"id": item["id"], "kind": item["kind"], **({"incident": item["incident"]}
                                                                 if item.get("incident") else {}),
                      "status": "ERROR", "reasons": [f"avaliador não executou: ambiente indisponível: {problem}"],
                      "duration_ms": 0, "observed": {}}
        else:
            result = _run_item(item, run)
        results.append(result)
        if on_result:
            on_result(result)
    return report.build(run_id, run_id, results, run.app_env)


def format_result(result: dict) -> str:
    label = f"{result['id']} ({result['incident']})" if result.get("incident") else result["id"]
    line = f"{result['status']:<5} {label}"
    for reason in result["reasons"]:
        line += f"\n      motivo: {reason}"
    return line

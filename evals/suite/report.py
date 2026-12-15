"""Relatório JSON de uma execução da suíte."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from . import checks, client

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "evals" / "reports"


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def git_info() -> dict:
    dirty = _git("status", "--porcelain", "--", "app")
    return {"sha": _git("rev-parse", "HEAD"), "app_tree": _git("rev-parse", "HEAD:app"),
            "app_dirty": bool(dirty) if dirty is not None else None}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def build(run_id: str, started_at: str, results: list[dict], app_env: str) -> dict:
    summary = {"total": len(results), "pass": 0, "fail": 0, "error": 0}
    for result in results:
        summary[result["status"].lower()] += 1
    return {
        "schema": 1,
        "run_id": run_id,
        "started_at": started_at,
        "finished_at": now_iso(),
        "git": git_info(),
        "environment": {"edge": client.EDGE_URL, "app_env": app_env},
        "summary": summary,
        "items": results,
    }


def write(report: dict, path: Path | None = None) -> Path:
    if path is None:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        path = REPORTS_DIR / f"run-{report['run_id'].replace(':', '').replace('-', '')}.json"
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    # Última barreira: o relatório nunca guarda CPF nem salário.
    text = checks.mask_pii(text)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path

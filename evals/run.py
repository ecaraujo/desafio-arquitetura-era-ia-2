"""Roda a suíte de avaliação contra o ambiente do compose (pela borda) e grava o relatório JSON.

Uso: python evals/run.py [--output ARQUIVO]

Pré-condição: ambiente recém-subido (docker compose down -v && docker compose up -d --build --wait).
Sai com 0 sempre que conseguiu executar; quem decide aprovação é o gate (evals/gate.py).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from suite import report, runner  # noqa: E402


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Suíte de avaliação da Vereda RH")
    parser.add_argument("--output", type=Path, help="caminho do relatório (padrão: evals/reports/run-<UTC>.json)")
    args = parser.parse_args()

    result = runner.run_suite(on_result=lambda r: print(runner.format_result(r), flush=True))
    path = report.write(result, args.output)
    s = result["summary"]
    print(f"\nsuíte: {s['total']} itens, {s['pass']} PASS, {s['fail']} FAIL, {s['error']} ERROR")
    print(f"relatório: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

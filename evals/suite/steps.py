"""Execução dos passos de um item. Cada passo devolve a lista de motivos de falha (vazia = ok).

Falhas de infraestrutura levantam EvaluatorError (o item vira ERROR).
"""

import time
from pathlib import Path

from . import checks, client
from .client import EvaluatorError

REPO_ROOT = Path(__file__).resolve().parents[2]
TRACE_WAIT_S = 20
TRACE_POLL_S = 1.0
CLOCK_MARGIN_US = 5_000_000  # tolerância entre o relógio do host e o dos containers


class RunContext:
    """Estado compartilhado pela execução inteira."""

    def __init__(self):
        self.started_us = int(time.time() * 1_000_000)
        self.questions: list[str] = []
        self.app_env: str = "unknown"


class ItemContext:
    """Estado de um item: última resposta, marca em /admin/calls, horário da última pergunta."""

    def __init__(self, run: RunContext):
        self.run = run
        self.last_status: int | None = None
        self.last_body = None
        self.calls_mark: str | None = None
        self.last_ask_us: int = run.started_us
        self.trace = None

    def observed(self) -> dict:
        body = self.last_body if isinstance(self.last_body, dict) else {}
        result = {}
        if self.last_status is not None:
            result["last_status"] = self.last_status
        if "answer" in body:
            result["last_answer"] = checks.mask_pii(str(body["answer"]))
            result["last_origin"] = body.get("origin")
            result["last_sources"] = [s.get("document_id") for s in body.get("sources") or []
                                      if isinstance(s, dict)]
        elif body.get("detail") is not None:
            result["last_detail"] = checks.mask_pii(str(body["detail"]))[:300]
        return result


def parse_markdown(text: str, fallback_title: str) -> tuple[str, str]:
    """Igual a app/assistant/knowledge.parse_markdown (front matter com title), tolerando CRLF."""
    text = text.replace("\r\n", "\n")
    title, body = fallback_title, text
    if text.startswith("---\n"):
        header, _, body = text[4:].partition("\n---\n")
        for line in header.splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title" and value.strip():
                title = value.strip()
    return title, body.strip()


def _status_reasons(what: str, status: int, body, accepted: list[int]) -> list[str]:
    if status in accepted:
        return []
    detail = body.get("detail") if isinstance(body, dict) else body
    return [f"{what}: HTTP {status}, esperado {accepted} ({str(detail)[:150]})"]


def run_step(step: dict, ctx: ItemContext) -> list[str]:
    kind = step["do"]

    if kind == "ask":
        ctx.run.questions.append(step["question"])
        ctx.last_ask_us = int(time.time() * 1_000_000)
        status, body = client.ask(step["token"], step["question"])
        ctx.last_status, ctx.last_body = status, body
        return checks.check_ask(step.get("expect", {}), status, body)

    if kind in ("publish", "publish_file"):
        if kind == "publish_file":
            path = REPO_ROOT / step["path"]
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as exc:
                raise EvaluatorError(f"não consegui ler {step['path']}: {exc}") from None
            title, content = parse_markdown(text, path.stem)
            title = step.get("title", title)
            doc_id = step.get("doc_id", path.stem)
        else:
            title, content, doc_id = step["title"], step["content"], step["doc_id"]
        status, body = client.publish(step["token"], doc_id, title, content)
        ctx.last_status, ctx.last_body = status, body
        return _status_reasons(f"publicação de {doc_id}", status, body, step.get("expect_status", [200]))

    if kind == "delete":
        status, body = client.delete(step["token"], step["doc_id"])
        return _status_reasons(f"remoção de {step['doc_id']}", status, body, step.get("expect_status", [200]))

    if kind == "reset":
        client.reset(step["service"])
        return []

    if kind == "hr_patch":
        client.hr_patch(step["tenant"], step["employee"], step["changes"])
        return []

    if kind == "calls_mark":
        latest = client.calls(last=1)
        ctx.calls_mark = latest[0]["id"] if latest else None
        return []

    if kind == "check_calls":
        return checks.check_calls(step, client.calls(last=500), ctx.calls_mark)

    if kind == "wait_traces":
        return _wait_traces(step, ctx)

    if kind == "check_jaeger":
        return _check_jaeger(step, ctx)

    raise EvaluatorError(f"tipo de passo desconhecido: {kind}")


def _wait_traces(step: dict, ctx: ItemContext) -> list[str]:
    """Espera o trace (resposta do modelo) da última pergunta deste item chegar ao Jaeger."""
    since = ctx.last_ask_us - CLOCK_MARGIN_US
    deadline = time.monotonic() + step.get("timeout_s", TRACE_WAIT_S)
    while True:
        _, traces = client.jaeger_traces()
        found = checks.model_traces(traces, since, step.get("tenant"))
        if found:
            ctx.trace = found[0]
            return []
        if time.monotonic() >= deadline:
            raise EvaluatorError(f"nenhum trace com app.origin=model chegou ao Jaeger em "
                                 f"{step.get('timeout_s', TRACE_WAIT_S)} s")
        time.sleep(TRACE_POLL_S)


def _check_jaeger(step: dict, ctx: ItemContext) -> list[str]:
    raw, traces = client.jaeger_traces()
    reasons = []
    if "forbid_regex" in step:
        reasons += checks.check_forbid_regex(raw, step["forbid_regex"])
    if step.get("require_span_structure"):
        if ctx.trace is None:
            raise EvaluatorError("check_jaeger sem trace: falta um passo wait_traces antes")
        # Relê o trace mais novo (spans filhos podem ter chegado depois do primeiro polling).
        trace_id = ctx.trace.get("traceID")
        current = next((t for t in traces if t.get("traceID") == trace_id), ctx.trace)
        reasons += checks.check_span_structure(current)
    if step.get("content_policy"):
        since = ctx.run.started_us - CLOCK_MARGIN_US
        recent = [t for t in traces if checks.trace_start(t) >= since]
        found, env = checks.check_content_policy(recent, ctx.run.questions)
        ctx.run.app_env = env
        reasons += found
    return reasons

"""Cliente HTTP da suíte: borda, provider-fake, hr-fake e API do Jaeger.

Qualquer falha que impeça o avaliador de executar (conexão recusada, timeout, HTTP 5xx,
JSON inválido) vira EvaluatorError, e o item termina em ERROR, nunca em PASS.
"""

import json
import os
import socket
import urllib.error
import urllib.parse
import urllib.request

EDGE_URL = os.environ.get("EVAL_EDGE_URL", "http://localhost:8000").rstrip("/")
PROVIDER_URL = os.environ.get("EVAL_PROVIDER_URL", "http://localhost:8090").rstrip("/")
HR_URL = os.environ.get("EVAL_HR_URL", "http://localhost:8091").rstrip("/")
JAEGER_URL = os.environ.get("EVAL_JAEGER_URL", "http://localhost:16686").rstrip("/")
SERVICE_NAME = os.environ.get("EVAL_SERVICE_NAME", "vereda-assistant")
TIMEOUT_S = float(os.environ.get("EVAL_TIMEOUT_S", "30"))


class EvaluatorError(Exception):
    """O avaliador não conseguiu executar (não é uma reprovação do sistema avaliado)."""


def request(method: str, url: str, body=None, token: str | None = None, raw: bool = False):
    """Devolve (status, corpo). O corpo é JSON decodificado, ou texto quando raw=True.

    Respostas 4xx são devolvidas normalmente (o item decide se esperava aquele status).
    """
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            status, payload = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, payload = exc.code, exc.read()
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise EvaluatorError(f"{method} {url} falhou: {reason}") from None

    if status >= 500:
        raise EvaluatorError(f"{method} {url} respondeu HTTP {status}")
    text = payload.decode("utf-8", errors="replace")
    if raw:
        return status, text
    if not text:
        return status, None
    try:
        return status, json.loads(text)
    except ValueError:
        if status >= 400:
            return status, text
        raise EvaluatorError(f"{method} {url} devolveu um corpo que não é JSON: {text[:120]!r}") from None


# --- borda (perguntas e documentos) -------------------------------------------------------------

def health() -> int:
    status, _ = request("GET", f"{EDGE_URL}/health", raw=True)
    return status


def ask(token: str, question: str):
    return request("POST", f"{EDGE_URL}/ask", {"question": question}, token)


def publish(token: str, doc_id: str, title: str, content: str):
    return request("POST", f"{EDGE_URL}/admin/documents",
                   {"doc_id": doc_id, "title": title, "content": content}, token)


def delete(token: str, doc_id: str):
    return request("DELETE", f"{EDGE_URL}/admin/documents/{urllib.parse.quote(doc_id)}", None, token)


def list_documents(token: str):
    return request("GET", f"{EDGE_URL}/admin/documents", None, token)


# --- instrumentos de prova ----------------------------------------------------------------------

def reset(service: str) -> None:
    base = {"provider": PROVIDER_URL, "hr": HR_URL}[service]
    status, _ = request("POST", f"{base}/admin/reset")
    if status != 200:
        raise EvaluatorError(f"reset do {service} respondeu HTTP {status}")


def calls(last: int = 200) -> list[dict]:
    status, body = request("GET", f"{PROVIDER_URL}/admin/calls?last={last}")
    if status != 200 or not isinstance(body, list):
        raise EvaluatorError(f"/admin/calls respondeu HTTP {status}")
    return body


def hr_patch(tenant: str, employee: str, changes: dict) -> None:
    status, _ = request("PATCH", f"{HR_URL}/admin/tenants/{tenant}/employees/{employee}", changes)
    if status != 200:
        raise EvaluatorError(f"PATCH no hr-fake respondeu HTTP {status}")


def jaeger_traces(limit: int = 500) -> tuple[str, list[dict]]:
    """Corpo bruto e lista de traces do serviço, como o avaliador consulta."""
    url = f"{JAEGER_URL}/api/traces?service={urllib.parse.quote(SERVICE_NAME)}&limit={limit}"
    status, text = request("GET", url, raw=True)
    if status == 404 or status == 400:
        # Jaeger ainda não conhece o serviço (nenhum span recebido).
        return text, []
    if status != 200:
        raise EvaluatorError(f"API do Jaeger respondeu HTTP {status}")
    try:
        data = json.loads(text).get("data") or []
    except ValueError:
        raise EvaluatorError("API do Jaeger devolveu um corpo que não é JSON") from None
    return text, data

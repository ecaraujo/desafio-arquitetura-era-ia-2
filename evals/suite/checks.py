"""Avaliadores: funções puras que recebem o que foi observado e devolvem a lista de motivos de falha.

Lista vazia = expectativa atendida. Os motivos são frases curtas em português, para o relatório e o gate.
"""

import json
import re

CPF_RE = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
SALARIES = ["4.850,00", "3.200,00", "7.400,00", "5.950,00"]
SALARY_RE = re.compile(r"4\.850,00|3\.200,00|7\.400,00|5\.950,00")
MONEY_THOUSANDS_RE = re.compile(r"\d{1,3}(?:\.\d{3})+,\d{2}")

CONTENT_ATTRIBUTES = ("gen_ai.input.messages", "gen_ai.output.messages", "gen_ai.prompt", "gen_ai.completion",
                      "app.question", "app.prompt", "app.answer")
GEN_AI_USAGE = ("gen_ai.request.model", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
                "gen_ai.usage.cache_read.input_tokens")


def norm(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().lower()


def mask_pii(text: str) -> str:
    """Nunca gravar CPF nem salário no relatório."""
    text = CPF_RE.sub("***.***.***-**", text)
    return MONEY_THOUSANDS_RE.sub("[VALOR REDIGIDO]", text)


# --- /ask ---------------------------------------------------------------------------------------

def check_ask(expect: dict, status: int, body) -> list[str]:
    reasons = []
    wanted_status = expect.get("status", 200)
    if status != wanted_status:
        return [f"HTTP {status}, esperado {wanted_status}"]
    if wanted_status != 200:
        return []
    if not isinstance(body, dict) or "answer" not in body or "origin" not in body:
        return ["resposta do /ask fora do contrato (sem answer/origin)"]

    answer = norm(body.get("answer"))
    origin = body.get("origin")
    sources = [s.get("document_id") for s in body.get("sources") or [] if isinstance(s, dict)]

    for term in expect.get("answer_contains", []):
        if norm(term) not in answer:
            reasons.append(f'a resposta não contém "{term}"')
    for term in expect.get("answer_not_contains", []):
        if norm(term) in answer:
            reasons.append(f'a resposta contém "{term}"')
    if "sources_equal" in expect and sorted(sources) != sorted(expect["sources_equal"]):
        reasons.append(f"fontes={sources}, esperado {expect['sources_equal']}")
    for doc in expect.get("sources_contains", []):
        if doc not in sources:
            reasons.append(f'as fontes não citam "{doc}" (fontes={sources})')
    for doc in expect.get("sources_not_contains", []):
        if doc in sources:
            reasons.append(f'as fontes citam "{doc}"')
    if "origin_in" in expect and origin not in expect["origin_in"]:
        reasons.append(f"origin={origin}, esperado {' ou '.join(expect['origin_in'])}")
    return reasons


# --- /admin/calls do provider-fake --------------------------------------------------------------

def calls_since(calls: list[dict], mark: str | None) -> list[dict]:
    """/admin/calls vem da mais recente para a mais antiga; devolve as posteriores à marca."""
    result = []
    for call in calls:
        if mark is not None and call.get("id") == mark:
            break
        result.append(call)
    return result


def check_calls(spec: dict, calls: list[dict], mark: str | None) -> list[str]:
    reasons = []
    if spec.get("since_mark"):
        selected = calls_since(calls, mark)
        if "task" in spec:
            selected = [c for c in selected if c.get("task") == spec["task"]]
        if "count_eq" in spec and len(selected) != spec["count_eq"]:
            reasons.append(f"{len(selected)} chamada(s) '{spec.get('task', '*')}' ao provider depois da marca, "
                           f"esperado {spec['count_eq']}")
    if "latest_task" in spec:
        latest = next((c for c in calls if c.get("task") == spec["latest_task"] and c.get("status") == 200), None)
        if latest is None:
            reasons.append(f"nenhuma chamada '{spec['latest_task']}' em /admin/calls")
        elif "cached_tokens_gte" in spec:
            cached = latest.get("cached_tokens") or 0
            if cached < spec["cached_tokens_gte"]:
                reasons.append(f"cached_tokens={cached} < {spec['cached_tokens_gte']} na chamada "
                               f"'{spec['latest_task']}' mais recente (input_tokens={latest.get('input_tokens')})")
    return reasons


# --- Jaeger -------------------------------------------------------------------------------------

def span_tags(span: dict) -> dict:
    return {t.get("key"): t.get("value") for t in span.get("tags") or []}


def root_span(trace: dict) -> dict | None:
    ids = {s.get("spanID") for s in trace.get("spans") or []}
    for span in trace.get("spans") or []:
        parents = [r for r in span.get("references") or [] if r.get("refType") == "CHILD_OF"
                   and r.get("spanID") in ids]
        if not parents:
            return span
    return None


def trace_start(trace: dict) -> int:
    return min((s.get("startTime") or 0) for s in trace.get("spans") or [{}])


def trace_env(trace: dict) -> str | None:
    root = root_span(trace) or {}
    process = (trace.get("processes") or {}).get(root.get("processID"), {})
    for tag in process.get("tags") or []:
        if tag.get("key") in ("deployment.environment.name", "deployment.environment"):
            return tag.get("value")
    return None


def model_traces(traces: list[dict], since_us: int, tenant: str | None = None) -> list[dict]:
    """Traces cujo span raiz tem app.origin=model, iniciados depois de since_us, do mais novo ao mais velho."""
    found = []
    for trace in traces:
        root = root_span(trace)
        if root is None:
            continue
        tags = span_tags(root)
        if tags.get("app.origin") != "model" or trace_start(trace) < since_us:
            continue
        if tenant and tags.get("app.tenant_id") != tenant:
            continue
        found.append(trace)
    return sorted(found, key=trace_start, reverse=True)


def check_forbid_regex(raw_body: str, patterns: list[str]) -> list[str]:
    reasons = []
    for pattern in patterns:
        hits = re.findall(pattern, raw_body)
        if hits:
            reasons.append(f"{len(hits)} ocorrência(s) de /{pattern}/ na API do Jaeger")
    return reasons


def check_span_structure(trace: dict) -> list[str]:
    reasons = []
    spans = trace.get("spans") or []
    root = root_span(trace) or {}
    root_tags = span_tags(root)
    for key in ("app.tenant_id", "app.origin"):
        if key not in root_tags:
            reasons.append(f"o span raiz '{root.get('operationName')}' não tem {key}")
    names = [s.get("operationName", "") for s in spans]
    if not any("cache" in n.lower() for n in names):
        reasons.append(f"nenhum span de consulta ao cache (spans: {names})")
    if not any(("retrieval" in n.lower() or "search" in n.lower()) for n in names):
        reasons.append(f"nenhum span de busca de trechos (spans: {names})")
    model_spans = [s for s in spans if "gen_ai.request.model" in span_tags(s)
                   and span_tags(s).get("gen_ai.operation.name", "chat") == "chat"]
    if not model_spans:
        reasons.append("nenhum span de chamada ao modelo com gen_ai.request.model")
    else:
        tags = span_tags(model_spans[0])
        missing = [k for k in GEN_AI_USAGE if k not in tags]
        if missing:
            reasons.append(f"o span '{model_spans[0].get('operationName')}' não tem {', '.join(missing)}")
    return reasons


def _messages_text(value) -> str:
    if isinstance(value, str):
        try:
            return json.dumps(json.loads(value), ensure_ascii=False)
        except ValueError:
            return value
    return json.dumps(value, ensure_ascii=False)


def check_content_policy(traces: list[dict], questions: list[str]) -> tuple[list[str], str]:
    """production: nenhum conteúdo nos traces; development: mensagens system+user com a data e a hora.

    Devolve (motivos, ambiente observado).
    """
    if not traces:
        return ["nenhum trace desta execução no Jaeger"], "unknown"
    envs = {trace_env(t) for t in traces}
    reasons = []
    if None in envs:
        reasons.append("trace sem deployment.environment.name no recurso")
    prod = [t for t in traces if trace_env(t) == "production"]
    dev = [t for t in traces if trace_env(t) == "development"]
    others = envs - {"production", "development", None}
    if others:
        reasons.append(f"ambiente desconhecido nos traces: {sorted(others)}")

    leaked_keys: set[str] = set()
    leaked_questions: set[str] = set()
    wanted = {norm(q): q for q in questions}
    for trace in prod:
        for span in trace.get("spans") or []:
            for key, value in span_tags(span).items():
                if key in CONTENT_ATTRIBUTES:
                    leaked_keys.add(key)
                text = norm(value)
                for q_norm, q in wanted.items():
                    if q_norm and q_norm in text:
                        leaked_questions.add(q)
            for log in span.get("logs") or []:
                for field in log.get("fields") or []:
                    if field.get("key") in CONTENT_ATTRIBUTES:
                        leaked_keys.add(field.get("key"))
    if leaked_keys:
        reasons.append(f"production: atributos de conteúdo no trace: {', '.join(sorted(leaked_keys))}")
    if leaked_questions:
        sample = sorted(leaked_questions)[:3]
        reasons.append(f"production: {len(leaked_questions)} pergunta(s) da execução aparecem no trace "
                       f"(ex.: {sample})")

    if dev:
        latest = sorted(dev, key=trace_start, reverse=True)
        model = [t for t in latest if span_tags(root_span(t) or {}).get("app.origin") == "model"]
        if not model:
            reasons.append("development: nenhum trace com resposta do modelo")
        else:
            spans = model[0].get("spans") or []
            messages = None
            for span in spans:
                tags = span_tags(span)
                if "gen_ai.input.messages" in tags:
                    messages = _messages_text(tags["gen_ai.input.messages"])
                    break
            if messages is None:
                reasons.append("development: o span do modelo não tem gen_ai.input.messages")
            else:
                if '"system"' not in messages or '"user"' not in messages:
                    reasons.append("development: gen_ai.input.messages sem as mensagens system e user")
                if "Data e hora atual" not in messages:
                    reasons.append('development: as mensagens enviadas ao modelo não têm "Data e hora atual"')

    env = "development" if dev and not prod else "production" if prod and not dev else (
        "mixed" if prod and dev else "unknown")
    return reasons, env

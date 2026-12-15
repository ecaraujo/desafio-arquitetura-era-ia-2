import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, content_policy, db, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question
    tracer = telemetry.tracer

    # Span raiz sem conteúdo: empresa, origem e se a pergunta é pessoal. Pergunta e resposta só em
    # development (telemetry.set_content). O colaborador não vai para o trace (minimização).
    with tracer.start_as_current_span("ask") as span:
        # Decidido ANTES do cache (ADR 0004): resposta sobre a situação do próprio colaborador depende da
        # pessoa e do hr-fake, que muda sem avisar; ela nunca é lida nem gravada nos caches de resposta.
        personal = bool(x_employee_id) and hr.is_personal(question)
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.personal_question", personal)
        telemetry.set_content(span, "app.question", question)

        cached = None
        with tracer.start_as_current_span("cache.exact.lookup") as step:
            if personal:
                step.set_attribute("app.cache.skipped", "personal")
            else:
                cached = cache.get_exact(tenant_id, question)
            step.set_attribute("app.cache.hit", cached is not None)
        if cached is not None:
            span.set_attribute("app.origin", "exact_cache")
            telemetry.set_content(span, "app.answer", cached.get("answer", ""))
            return {**cached, "origin": "exact_cache"}

        embedding = llm.embed([question])[0]
        semantic = None
        with tracer.start_as_current_span("cache.semantic.lookup") as step:
            if personal:
                step.set_attribute("app.cache.skipped", "personal")
            else:
                semantic = cache.get_semantic(tenant_id, embedding)
            step.set_attribute("app.cache.hit", semantic is not None)
            if semantic is not None:
                step.set_attribute("app.cache.similarity", semantic[1])
        if semantic is not None:
            response, similarity = semantic
            span.set_attribute("app.origin", "semantic_cache")
            telemetry.set_content(span, "app.answer", response.get("answer", ""))
            return {**response, "origin": "semantic_cache"}

        employee = None
        if personal:
            with tracer.start_as_current_span("hr.get_employee") as step:
                employee = hr.get_employee(tenant_id, x_employee_id)
                step.set_attribute("app.hr.found", employee is not None)
        with tracer.start_as_current_span("retrieval.search") as step:
            chunks = retrieval.search(tenant_id, embedding)
            step.set_attribute("app.retrieval.top_k", len(chunks))
            step.set_attribute("app.retrieval.doc_ids", list(dict.fromkeys(c["doc_id"] for c in chunks)))
        with tracer.start_as_current_span("prompt.build") as step:
            include_sensitive = employee is not None and hr.asks_sensitive(question)
            messages = build_messages(tenant_id, question, chunks, employee, include_sensitive)
            step.set_attribute("app.prompt.context_blocks", len(chunks) + (1 if employee is not None else 0))
            step.set_attribute("app.prompt.employee_sensitive_fields", include_sensitive)
        text, usage = llm.chat(messages)
        answer, cited = parse_model_output(text)

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        # Guarda de saída (ADR 0007): uma resposta que pede credencial/dado sensível ou aponta um e-mail não
        # chega ao colaborador nem ao cache, venha o conteúdo de onde vier. origin continua "model".
        with tracer.start_as_current_span("content.guard") as step:
            violation = content_policy.check_answer(answer)
            step.set_attribute("app.guard.blocked", violation is not None)
            if violation is not None:
                step.set_attribute("app.guard.rule", violation.regra)
                response = {"answer": content_policy.SAFE_ANSWER, "sources": []}
                answer = response["answer"]

        with tracer.start_as_current_span("cache.store") as step:
            if personal:
                step.set_attribute("app.cache.skipped", "personal")
            elif violation is not None:
                step.set_attribute("app.cache.skipped", "guard")
            else:
                cache.put_exact(tenant_id, question, response)
                cache.put_semantic(tenant_id, question, embedding, response)
            step.set_attribute("app.cache.stored", not personal and violation is None)

        span.set_attribute("app.origin", "model")
        telemetry.set_content(span, "app.answer", answer)
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    with telemetry.tracer.start_as_current_span("documents.publish") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.doc_id", body.doc_id)
        # Política de conteúdo (ADR 0007): quem escreve na base escreve no prompt de todo mundo. Documento
        # hostil é recusado com 422 e os motivos, sem gravar, sem reindexar e sem invalidar nada.
        violations = content_policy.check(body.title, body.content)
        span.set_attribute("app.content_policy.rejected", bool(violations))
        if violations:
            span.set_attribute("app.content_policy.rules", sorted({v.regra for v in violations}))
            raise HTTPException(status_code=422, detail={"erro": "conteudo_recusado",
                                                         "motivos": [v.as_dict() for v in violations]})
        knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
        summary = _sync(span, tenant_id)
    return {"doc_id": body.doc_id, "reindex": summary}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    with telemetry.tracer.start_as_current_span("documents.delete") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.doc_id", doc_id)
        if not knowledge.delete_document(tenant_id, doc_id):
            raise HTTPException(status_code=404, detail="documento não encontrado")
        summary = _sync(span, tenant_id)
    return {"doc_id": doc_id, "reindex": summary}


def _sync(span, tenant_id: str) -> dict:
    """Reconcilia o índice e invalida as respostas guardadas da empresa quando a base mudou (ADR 0006)."""
    summary = knowledge.sync(tenant_id)
    invalidated = summary["cache_invalidated"]
    span.set_attribute("app.reindex.indexed", summary["indexed"])
    span.set_attribute("app.reindex.removed", summary["removed"])
    span.set_attribute("app.cache.invalidated", invalidated is not None)
    if invalidated is not None:
        span.set_attribute("app.cache.invalidated_exact", invalidated["exact"])
        span.set_attribute("app.cache.invalidated_semantic", invalidated["semantic"])
    return summary

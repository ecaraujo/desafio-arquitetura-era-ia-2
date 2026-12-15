"""Traces da aplicação, exportados por OTLP/HTTP para o OpenTelemetry Collector.

Política (ADR 0003): os spans descrevem as etapas do /ask sem conteúdo. Pergunta, mensagens enviadas ao
modelo e resposta só entram no trace por set_content(), que obedece a config.CAPTURE_CONTENT
(development). O Collector redige CPF e salário antes do Jaeger, em qualquer ambiente.
"""

import json

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from . import config


def setup() -> None:
    resource = Resource.create({"service.name": config.OTEL_SERVICE_NAME,
                                "deployment.environment.name": config.APP_ENV})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=f"{config.OTEL_EXPORTER_OTLP_ENDPOINT}/v1/traces")
    provider.add_span_processor(BatchSpanProcessor(exporter, schedule_delay_millis=1000))
    trace.set_tracer_provider(provider)


tracer = trace.get_tracer("assistant")


def set_content(span, key: str, value) -> None:
    """Grava um atributo de conteúdo somente quando o ambiente permite (development)."""
    if not config.CAPTURE_CONTENT:
        return
    if not isinstance(value, (str, bool, int, float)):
        value = json.dumps(value, ensure_ascii=False)
    span.set_attribute(key, value)


def genai_messages(messages: list[dict]) -> list[dict]:
    """Mensagens no formato das GenAI semantic conventions (role + parts)."""
    return [{"role": m["role"], "parts": [{"type": "text", "content": m["content"]}]} for m in messages]

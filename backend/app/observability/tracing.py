from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter


def setup_tracing(service_name="hr-policy-fastapi"):
    provider = TracerProvider(
        resource=Resource.create({
            "service.name": service_name
        })
    )

    exporter = OTLPSpanExporter(
        endpoint="http://localhost:4318/v1/traces"
    )

    provider.add_span_processor(
        BatchSpanProcessor(exporter)
    )

    trace.set_tracer_provider(provider)
    return provider
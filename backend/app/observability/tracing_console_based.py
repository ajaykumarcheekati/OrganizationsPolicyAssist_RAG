
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
)



def setup_tracing(service_name: str):
    provider = TracerProvider(
        resource=Resource.create({
            "service.name": service_name
        })
    )

    provider.add_span_processor(
        BatchSpanProcessor(ConsoleSpanExporter())
    )

    trace.set_tracer_provider(provider)

    return provider


tracer = trace.get_tracer("hr-policy-assistant")

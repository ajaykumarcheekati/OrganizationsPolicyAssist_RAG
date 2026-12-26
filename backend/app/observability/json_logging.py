import json
import logging
import sys
import traceback
from datetime import datetime, timezone

from opentelemetry import trace


class JsonFormatter(logging.Formatter):
    def format(self, record):
        span = trace.get_current_span()
        context = span.get_span_context()

        trace_id = (
            format(context.trace_id, "032x")
            if context.is_valid
            else None
        )

        span_id = (
            format(context.span_id, "016x")
            if context.is_valid
            else None
        )

        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "service": "hr-policy-fastapi",
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_id,
            "span_id": span_id,
        }

        if record.exc_info:
            payload["exception_type"] = (
                record.exc_info[0].__name__
            )
            payload["exception"] = "".join(
                traceback.format_exception_only(
                    record.exc_info[0],
                    record.exc_info[1],
                )
            ).strip()

        for key in (
            "request_id",
            "method",
            "path",
            "status_code",
            "duration_ms",
        ):
            if hasattr(record, key):
                payload[key] = getattr(record, key)        

        return json.dumps(payload)


def configure_json_logging():
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
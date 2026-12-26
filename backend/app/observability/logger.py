import json
import logging
import sys
from datetime import datetime, timezone

logger = logging.getLogger("hr_ai_assistant")
logger.setLevel(logging.INFO)
logging.exception("Enterprise agent request failed")

if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)

logger.propagate = False


def log_event(request_id, event, **fields):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "event": event,
        **fields
    }

    logger.info(json.dumps(record, default=str))

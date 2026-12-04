
import os
from datetime import datetime, timedelta, timezone

import jwt

ISSUER = "hr-policy-fastapi"
AUDIENCE = "hr-policy-mcp"


def create_identity_token(employee_id: str) -> str:
    secret = os.environ["MCP_AUTH_SECRET"]
    now = datetime.now(timezone.utc)

    return jwt.encode(
        {
            "sub": employee_id,
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        secret,
        algorithm="HS256",
    )


def verify_identity_token(token: str) -> str:
    secret = os.environ["MCP_AUTH_SECRET"]

    claims = jwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={"require": ["sub", "iss", "aud", "iat", "exp"]},
    )

    return claims["sub"]


import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash

load_dotenv()

password_hash = PasswordHash.recommended()

# Development-only employee directory.
# Password hashes are loaded from environment variables.
USERS = {
    "E101": {
        "password_hash": os.getenv("E101_PASSWORD_HASH"),
        "role": "employee",
        "manager_id": "M101",
    },
    "E102": {
        "password_hash": os.getenv("E102_PASSWORD_HASH"),
        "role": "employee",
        "manager_id": "M002",
    },
    "M101": {
        "password_hash": os.getenv("M101_PASSWORD_HASH"),
        "role": "manager",
    },
    "M002": {
        "password_hash": os.getenv("M002_PASSWORD_HASH"),
        "role": "manager",
    },
}

AUTH_ISSUER = "hr-policy-login"
AUTH_AUDIENCE = "hr-policy-fastapi"


from pwdlib.exceptions import UnknownHashError

def authenticate_user(employee_id: str, password: str):
    user = USERS.get(employee_id)

    if not user or not user["password_hash"]:
        return None

    try:
        valid = password_hash.verify(
            password,
            user["password_hash"]
        )
    except UnknownHashError:
        return None

    if not valid:
        return None

    return {
        "employee_id": employee_id,
        "role": user["role"],
    }

def create_user_token(user: dict) -> str:
    now = datetime.now(timezone.utc)

    return jwt.encode(
        {
            "sub": user["employee_id"],
            "role": user["role"],
            "iss": AUTH_ISSUER,
            "aud": AUTH_AUDIENCE,
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        os.environ["USER_AUTH_SECRET"],
        algorithm="HS256",
    )


def verify_user_token(token: str) -> dict:
    claims = jwt.decode(
        token,
        os.environ["USER_AUTH_SECRET"],
        algorithms=["HS256"],
        issuer=AUTH_ISSUER,
        audience=AUTH_AUDIENCE,
        options={
            "require": [
                "sub", "role", "iss", "aud", "iat", "exp"
            ]
        },
    )

    employee_id = claims["sub"]
    user = USERS.get(employee_id)

    if not user or claims["role"] != user["role"]:
        raise jwt.InvalidTokenError(
            "Unknown user or invalid role"
        )

    return {
        "employee_id": employee_id,
        "role": user["role"],
    }

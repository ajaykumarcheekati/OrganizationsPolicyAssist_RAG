
import jwt

from mcp.server.auth.provider import (
    AccessToken,
    TokenVerifier,
)

from app.security.identity import verify_identity_token


class HRTokenVerifier(TokenVerifier):

    async def verify_token(
        self,
        token: str,
    ) -> AccessToken | None:

        try:
            employee_id = verify_identity_token(token)

        except jwt.InvalidTokenError:
            return None

        return AccessToken(
            token=token,
            client_id="hr-policy-fastapi",
            scopes=["hr:leave:read"],
            subject=employee_id,
        )

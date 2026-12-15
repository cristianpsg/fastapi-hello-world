"""Bearer token verification for tokens issued by authentik.

The API never sees a password. A client logs in at authentik (authorization code
flow with PKCE) and sends the resulting access token. This module checks the
signature against authentik's published keys (JWKS), plus issuer, audience and
expiry, and optionally that the user is in a given group.

Settings come from the environment:

AUTHENTIK_ISSUER          issuer of the application, exactly as it appears in the token's `iss`,
                          e.g. https://authentik.example.net/application/o/fastapi/
AUTHENTIK_CLIENT_ID       client ID of the provider; the token's `aud` must match it
AUTHENTIK_JWKS_URL        optional, where to fetch the keys (default: <issuer>jwks/)
AUTHENTIK_REQUIRED_GROUP  optional, the user must be a member of this group
"""

import logging
import os
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

logger = logging.getLogger("auth")

# auto_error is off so a missing token is a 401 with WWW-Authenticate, not a 403.
# The scheme also makes the "Authorize" button appear in /docs.
bearer_scheme = HTTPBearer(auto_error=False, description="Access token issued by authentik")

# authentik signs with RS256 when the provider has a signing key. Pinning the
# algorithm stops a token from choosing a weaker one (for example HS256).
ALGORITHMS = ["RS256"]


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


@lru_cache
def _jwks_client(url: str) -> PyJWKClient:
    # Keys are cached for an hour and re-fetched once if a token uses an unknown key id.
    return PyJWKClient(url, cache_keys=True, lifespan=3600, timeout=5)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    issuer = os.getenv("AUTHENTIK_ISSUER", "")
    client_id = os.getenv("AUTHENTIK_CLIENT_ID", "")
    if not issuer or not client_id:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if credentials is None:
        raise _unauthorized("Missing bearer token")

    token = credentials.credentials
    jwks_url = os.getenv("AUTHENTIK_JWKS_URL") or f"{issuer.rstrip('/')}/jwks/"

    try:
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
        claims: dict[str, Any] = jwt.decode(
            token,
            signing_key.key,
            algorithms=ALGORITHMS,
            audience=client_id,
            issuer=issuer,
            options={"require": ["exp", "iss", "aud", "sub"]},
            leeway=10,
        )
    except jwt.PyJWKClientConnectionError:
        # Our problem, not the caller's: do not tell them their token is bad.
        logger.warning("Could not fetch the signing keys from %s", jwks_url)
        raise HTTPException(status_code=503, detail="Could not reach the identity provider")
    except jwt.PyJWTError:
        raise _unauthorized("Invalid or expired token")

    required_group = os.getenv("AUTHENTIK_REQUIRED_GROUP", "")
    if required_group and required_group not in claims.get("groups", []):
        raise HTTPException(status_code=403, detail="Not a member of the required group")

    return claims

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

import auth
from main import create_app

ISSUER = "https://idp.example/application/o/fastapi/"
CLIENT_ID = "fastapi"


@pytest.fixture(scope="session")
def private_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="session")
def other_private_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJwks:
    """Stands in for PyJWKClient: always returns the test public key."""

    def __init__(self, public_key):
        self.public_key = public_key

    def get_signing_key_from_jwt(self, token):
        return type("Key", (), {"key": self.public_key})()


@pytest.fixture
def auth_env(monkeypatch, private_key):
    monkeypatch.setenv("AUTHENTIK_ISSUER", ISSUER)
    monkeypatch.setenv("AUTHENTIK_CLIENT_ID", CLIENT_ID)
    monkeypatch.delenv("AUTHENTIK_REQUIRED_GROUP", raising=False)
    monkeypatch.delenv("AUTHENTIK_JWKS_URL", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setattr(auth, "_jwks_client", lambda url: FakeJwks(private_key.public_key()))
    return monkeypatch


@pytest.fixture
def client(auth_env):
    return TestClient(create_app())


@pytest.fixture
def make_token(private_key):
    def _make(key=None, algorithm="RS256", **overrides):
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": "user-1",
            "preferred_username": "tester",
            "email": "tester@example.net",
            "groups": ["api-users"],
            "iat": now,
            "exp": now + 300,
        }
        claims.update(overrides)
        # None removes a claim
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, key if key is not None else private_key, algorithm=algorithm)

    return _make


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}

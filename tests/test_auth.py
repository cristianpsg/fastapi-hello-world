import time

import jwt
import pytest
from fastapi.testclient import TestClient

import auth
from main import create_app
from tests.conftest import CLIENT_ID, ISSUER, bearer


def test_public_endpoints_need_no_token(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200


def test_me_without_token_is_401(client):
    response = client.get("/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_me_with_valid_token(client, make_token):
    response = client.get("/me", headers=bearer(make_token()))
    assert response.status_code == 200
    assert response.json() == {
        "sub": "user-1",
        "username": "tester",
        "name": None,
        "email": "tester@example.net",
        "groups": ["api-users"],
    }


def test_expired_token_is_401(client, make_token):
    token = make_token(exp=int(time.time()) - 3600)
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_wrong_audience_is_401(client, make_token):
    token = make_token(aud="some-other-app")
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_wrong_issuer_is_401(client, make_token):
    token = make_token(iss="https://evil.example/application/o/fastapi/")
    assert client.get("/me", headers=bearer(token)).status_code == 401


@pytest.mark.parametrize("claim", ["exp", "iss", "aud", "sub"])
def test_missing_required_claim_is_401(client, make_token, claim):
    token = make_token(**{claim: None})
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_token_signed_with_another_key_is_401(client, make_token, other_private_key):
    token = make_token(key=other_private_key)
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_hs256_token_is_rejected(client, make_token):
    """A token must not be able to pick a weaker algorithm."""
    token = make_token(key="a-shared-secret-that-is-long-enough-for-hs256", algorithm="HS256")
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_unsigned_token_is_rejected(client):
    now = int(time.time())
    token = jwt.encode(
        {"iss": ISSUER, "aud": CLIENT_ID, "sub": "x", "exp": now + 300}, key=None, algorithm="none"
    )
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_garbage_token_is_401(client):
    assert client.get("/me", headers=bearer("not-a-jwt")).status_code == 401


def test_wrong_scheme_is_401(client, make_token):
    response = client.get("/me", headers={"Authorization": f"Basic {make_token()}"})
    assert response.status_code == 401


def test_not_configured_is_503(monkeypatch):
    monkeypatch.delenv("AUTHENTIK_ISSUER", raising=False)
    monkeypatch.delenv("AUTHENTIK_CLIENT_ID", raising=False)
    client = TestClient(create_app())
    assert client.get("/me", headers=bearer("whatever")).status_code == 503
    assert client.get("/health").status_code == 200  # the rest keeps working


def test_identity_provider_unreachable_is_503(auth_env, make_token):
    class Down:
        def get_signing_key_from_jwt(self, token):
            raise jwt.PyJWKClientConnectionError("connection refused")

    auth_env.setattr(auth, "_jwks_client", lambda url: Down())
    client = TestClient(create_app())
    assert client.get("/me", headers=bearer(make_token())).status_code == 503


class TestRequiredGroup:
    def test_member_is_allowed(self, auth_env, make_token):
        auth_env.setenv("AUTHENTIK_REQUIRED_GROUP", "api-users")
        client = TestClient(create_app())
        assert client.get("/me", headers=bearer(make_token())).status_code == 200

    def test_non_member_is_403(self, auth_env, make_token):
        auth_env.setenv("AUTHENTIK_REQUIRED_GROUP", "api-users")
        client = TestClient(create_app())
        token = make_token(groups=["somebody-else"])
        assert client.get("/me", headers=bearer(token)).status_code == 403

    def test_token_without_groups_claim_is_403(self, auth_env, make_token):
        auth_env.setenv("AUTHENTIK_REQUIRED_GROUP", "api-users")
        client = TestClient(create_app())
        assert client.get("/me", headers=bearer(make_token(groups=None))).status_code == 403


class TestCors:
    ORIGIN = "https://login.example"

    def preflight(self, client, origin):
        return client.options(
            "/me",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )

    def test_allowed_origin_can_call_with_the_authorization_header(self, auth_env):
        auth_env.setenv("CORS_ORIGINS", f"{self.ORIGIN}, https://other.example")
        client = TestClient(create_app())
        response = self.preflight(client, self.ORIGIN)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == self.ORIGIN
        assert "authorization" in response.headers["access-control-allow-headers"].lower()

    def test_other_origin_is_not_allowed(self, auth_env):
        auth_env.setenv("CORS_ORIGINS", self.ORIGIN)
        client = TestClient(create_app())
        response = self.preflight(client, "https://evil.example")
        assert "access-control-allow-origin" not in response.headers

    def test_cors_is_off_by_default(self, client):
        response = self.preflight(client, self.ORIGIN)
        assert "access-control-allow-origin" not in response.headers

    def test_actual_response_carries_the_header(self, auth_env, make_token):
        auth_env.setenv("CORS_ORIGINS", self.ORIGIN)
        client = TestClient(create_app())
        response = client.get("/me", headers={**bearer(make_token()), "Origin": self.ORIGIN})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == self.ORIGIN

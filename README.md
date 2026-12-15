# fastapi-hello-world

A minimal FastAPI Hello World API, deployed to k3s (arm64) with GitHub Actions, Argo CD and the [generic-service chart](https://github.com/cristianpsg/helm-charts).

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
fastapi dev main.py
```

API: http://127.0.0.1:8000 - Docs: http://127.0.0.1:8000/docs

## Authentication

`GET /me` and any endpoint that depends on `get_current_user` need `Authorization: Bearer <token>`, an access token
issued by authentik. The API only verifies tokens (signature from authentik's JWKS, issuer, audience, expiry); it never
sees a password. Get a token by logging in at the [login-mockup](https://github.com/cristianpsg/login-mockup) page.
`/`, `/health` and the docs stay public. In `/docs`, use **Authorize** and paste the token to try `/me`.

| Variable | Required | Meaning |
| --- | --- | --- |
| `AUTHENTIK_ISSUER` | yes | Issuer of the application, exactly as in the token's `iss`, e.g. `https://authentik.enubilo.opik.net/application/o/fastapi/` |
| `AUTHENTIK_CLIENT_ID` | yes | Client ID of the provider. The token's `aud` must match |
| `AUTHENTIK_JWKS_URL` | no | Where to fetch the keys (default: `<issuer>jwks/`) |
| `AUTHENTIK_REQUIRED_GROUP` | no | The user must belong to this group (needs the `groups` claim in the token) |
| `CORS_ORIGINS` | no | Comma-separated origins allowed to call the API from a browser. Empty: none |

Without `AUTHENTIK_ISSUER` and `AUTHENTIK_CLIENT_ID`, protected endpoints answer `503` and the rest keeps working.
Responses: `401` missing, invalid or expired token; `403` not in the required group; `503` authentication not configured
or the identity provider is unreachable.

## Test

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Delivery flow

| Event | Result | Deployed to |
| --- | --- | --- |
| Pull request opened or updated | Test, then publish image `X.Y.Z-pr.N.gSHA` | dev |
| Pull request merged | release-please opens or updates the release PR | nothing |
| Release PR merged | Tag and GitHub release, publish image `X.Y.Z` | prod |

- Image: `ghcr.io/cristianpsg/fastapi-hello-world`
- Chart: `oci://ghcr.io/cristianpsg/charts/generic-service` (versioned separately)
- Environments: [fastapi-hello-world-gitops](https://github.com/cristianpsg/fastapi-hello-world-gitops)

Use [Conventional Commits](https://www.conventionalcommits.org/) in PR titles (`feat:`, `fix:`) and squash merge.

## Repository setup

- Actions secret `GITOPS_TOKEN`: fine-grained token with Contents read and write on the GitOps repo only.
- Settings > Actions > General: allow GitHub Actions to create and approve pull requests.

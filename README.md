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

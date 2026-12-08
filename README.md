# fastapi-hello-world

A minimal FastAPI Hello World API.

## Run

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

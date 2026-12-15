import os
from typing import Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from auth import get_current_user


def create_app() -> FastAPI:
    app = FastAPI(title="Hello World API")

    # Browsers may call the API from these origins only (comma separated).
    # Empty means no cross-origin access.
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET"],
            allow_headers=["Authorization"],
        )

    @app.get("/")
    def hello_world() -> dict[str, str]:
        return {"message": "Hello World"}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/me")
    def me(claims: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        """Who the bearer token belongs to."""
        return {
            "sub": claims["sub"],
            "username": claims.get("preferred_username"),
            "name": claims.get("name"),
            "email": claims.get("email"),
            "groups": claims.get("groups", []),
        }

    return app


app = create_app()

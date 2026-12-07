from fastapi import FastAPI
from python_backend_server import create_app, get_settings
from python_backend_server.auth import JWTAuth, StaticKeySource
from python_backend_server.core import get_logger
from python_backend_server.database import Database

from app.config import get_service_settings
from app.security import RBAC
from app.tokens import ALGORITHM, TokenSigner
from endpoints import ENDPOINT_ROUTERS

SERVICE_NAME = "python-stater-template"


def create_server() -> FastAPI:
    settings = get_settings()
    service_settings = get_service_settings()
    if not settings.auth.jwt_issuer or not settings.auth.jwt_audience:
        raise RuntimeError("Set JWT_ISSUER and JWT_AUDIENCE: they go into every access token")

    app = create_app(
        service_name=SERVICE_NAME,
        api_version="v1",
        description="Authentication and user management, with users stored in PostgreSQL.",
        routers=ENDPOINT_ROUTERS,
        settings=settings,
    )
    # app.state.database, the "database" readiness check, pool disposal at
    # shutdown, and 409/503 handlers for unhandled database errors.
    database = Database.from_settings(settings)
    database.install(app)

    async def warm_up_database(_: FastAPI) -> None:
        # Open the first pooled connection before serving: on a remote or
        # serverless database (Neon) it can take seconds, longer than the
        # readiness check allows. A failure only logs: the replica then
        # reports not-ready instead of crash-looping.
        try:
            await database.ping()
        except Exception as error:
            get_logger().warning(
                "Database not reachable at startup", extra={"error": type(error).__name__}
            )

    app.state.lifecycle.on_startup(warm_up_database)

    # This service signs its own access tokens (POST /auth/login) and validates
    # them with the matching public key; other services can trust the same key
    # through GET /api/v1/auth/jwks.json.
    signer = TokenSigner.from_pem(
        service_settings.signing_key_pem(),
        issuer=settings.auth.jwt_issuer,
        audience=settings.auth.jwt_audience[0],
        ttl_seconds=service_settings.auth_access_token_ttl_seconds,
    )
    app.state.token_signer = signer
    key_source = StaticKeySource(signer.jwks_json, allowed_algorithms=[ALGORITHM])
    JWTAuth.from_settings(settings, rbac=RBAC, key_source=key_source).install(app)
    return app

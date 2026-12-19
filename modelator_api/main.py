"""Сборка приложения: маршруты, запрет кэширования и OpenAPI-документация."""

from typing import Any

from fastapi import FastAPI, applications
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from modelator_api.api.errors import install_error_handlers
from modelator_api.api.routes import auth, models
from modelator_api.config import SESSION_COOKIE, Settings
from modelator_api.generation import create_generator
from modelator_api.ratelimit import RateLimiter
from modelator_api.storage import Store

API_DESCRIPTION = (
    "Контракт React-клиента для MVP. Все запросы идут через /api на том же домене. "
    "Для приватных ответов Cache-Control: private, no-store. Не возвращать пароли, "
    "хеши или токены в JSON."
)
_OPERATIONS = {"get", "post"}
_PUBLIC_OPERATIONS = {"register", "login", "logout"}


def _no_store(send: Send) -> Send:
    async def wrapped(message: Message) -> None:
        if message["type"] == "http.response.start":
            headers = [(k, v) for k, v in message.get("headers", []) if k != b"cache-control"]
            headers.append((b"cache-control", b"private, no-store"))
            message["headers"] = headers
        await send(message)

    return wrapped


class NoStore:
    """Cache-Control: private, no-store на любом ответе /api, включая отказы маршрутизатора."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("/api/"):
            send = _no_store(send)
        await self.app(scope, receive, send)


def _build_openapi(app: FastAPI) -> dict[str, Any]:
    """Схема из кода, приведённая к контракту: безопасность и только заявленные ответы."""
    schema = applications.get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        openapi_version=app.openapi_version,
        routes=app.routes,
        servers=[{"url": "/"}],
    )
    schema.setdefault("components", {}).setdefault("securitySchemes", {})["session"] = {
        "type": "apiKey",
        "in": "cookie",
        "name": SESSION_COOKIE,
    }
    schema["security"] = [{"session": []}]
    for path in schema["paths"].values():
        for method, operation in path.items():
            if method not in _OPERATIONS:
                continue
            responses = operation["responses"]
            for status, response in list(responses.items()):
                content = response.get("content", {})
                for media_type, item in list(content.items()):
                    # FastAPI добавляет пустой ответ 200 и ошибку 422, которой нет в контракте.
                    schema_ref = item.get("schema")
                    auto_json = media_type == "application/json" and schema_ref == {}
                    auto_422 = (
                        status == "422"
                        and isinstance(schema_ref, dict)
                        and schema_ref.get("$ref") == "#/components/schemas/HTTPValidationError"
                    )
                    if auto_json or auto_422:
                        del content[media_type]
                if "content" in response and not response["content"]:
                    del responses[status]
            if "200" in responses:
                responses["200"]["description"] = "Успешно"
            operation["responses"] = dict(sorted(responses.items()))
            if operation.get("operationId") in _PUBLIC_OPERATIONS:
                operation["security"] = []
    schemas = schema["components"].get("schemas", {})
    for name in ("HTTPValidationError", "ValidationError"):
        schemas.pop(name, None)
    # Единственная допустимая версия согласия — настроенная на сервере.
    schemas["RegisterRequest"]["properties"]["consentVersion"]["enum"] = [
        app.state.settings.consent_version
    ]
    return schema


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Modelator API", version="1.0.0", description=API_DESCRIPTION)
    app.state.settings = settings
    app.state.store = Store()
    app.state.generator = create_generator(settings.generator)
    app.state.limiter = RateLimiter(
        settings.rate_limit_attempts, settings.rate_limit_window_seconds
    )
    app.add_middleware(NoStore)
    install_error_handlers(app)
    app.include_router(auth.router)
    app.include_router(models.router)
    app.openapi = lambda: _build_openapi(app)
    return app


#: Точка входа uvicorn: `uvicorn modelator_api.main:app`.
app = create_app()

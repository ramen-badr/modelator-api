"""Общие проверки запроса для маршрутов контракта: источник, размер и тип тела."""

from urllib.parse import urlsplit

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from modelator_api.api.errors import Code, error_response

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _is_json(content_type: str) -> bool:
    media_type = content_type.split(";", 1)[0].strip().lower()
    return media_type.startswith("application/") and (
        media_type == "application/json" or media_type.endswith("+json")
    )


def _same_origin(origin: str, scheme: str, host_header: str) -> bool:
    try:
        source = urlsplit(origin)
        target = urlsplit(f"//{host_header}")
        ports = (
            source.port or _DEFAULT_PORTS.get(source.scheme),
            target.port or _DEFAULT_PORTS.get(scheme),
        )
    except ValueError:  # повреждённый порт в заголовке
        return False
    return source.scheme == scheme and source.hostname == target.hostname and ports[0] == ports[1]


def _origin_allowed(request: Request, allowed_origins: list[str]) -> bool:
    origin = request.headers.get("origin")
    if origin is None:
        # Клиенты не из браузера не шлют Origin; Sec-Fetch-Site закрывает случаи,
        # когда браузер отправил запрос вовсе без Origin.
        return request.headers.get("sec-fetch-site", "").lower() != "cross-site"
    allowed = {configured.rstrip("/").lower() for configured in allowed_origins}
    if origin.rstrip("/").lower() in allowed:
        return True
    return _same_origin(origin, request.url.scheme, request.headers.get("host", ""))


async def _check(request: Request) -> JSONResponse | None:
    settings = request.app.state.settings
    if not _origin_allowed(request, settings.allowed_origins):
        return error_response(403, Code.BAD_ORIGIN)
    limit = settings.max_body_bytes
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        return error_response(413, Code.BODY_TOO_LARGE)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            return error_response(413, Code.BODY_TOO_LARGE)
        body += chunk
    request._body = bytes(body)  # FastAPI возьмёт прочитанное тело из кэша запроса
    if not _is_json(request.headers.get("content-type", "")):
        return error_response(415, Code.UNSUPPORTED_MEDIA_TYPE)
    if not body.strip():
        return error_response(400, Code.EMPTY_BODY)
    return None


class GuardedRoute(APIRoute):
    """Маршрут, на котором проверки выполняются после выбора маршрута, но до обработчика."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def guarded(request: Request) -> Response:
            if request.method not in _SAFE_METHODS:
                rejection = await _check(request)
                if rejection is not None:
                    return rejection
            return await handler(request)

        return guarded

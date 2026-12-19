"""Ошибки API: единый формат {message, code} для всех ответов, включая 400 вместо 422."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("modelator_api")

MALFORMED_JSON = "Тело запроса должно быть корректным JSON-объектом."
WRONG_SHAPE = "Некорректная структура запроса: проверьте набор полей."


class Code:
    """Коды ошибок API. Коды генератора (EMPTY_BUFFER, EXPORT_FAILED, LIMIT_REACHED)
    приходят из GeneratorError и уходят в ответ как есть."""

    VALIDATION = "VALIDATION_ERROR"
    EMPTY_BODY = "EMPTY_BODY"
    CONSENT_OUTDATED = "CONSENT_OUTDATED"
    NO_SESSION = "NO_SESSION"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    BAD_ORIGIN = "BAD_ORIGIN"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    EMAIL_TAKEN = "EMAIL_TAKEN"
    NO_MODEL = "NO_MODEL"
    BODY_TOO_LARGE = "BODY_TOO_LARGE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    GENERATOR_UNAVAILABLE = "GENERATOR_UNAVAILABLE"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL = "INTERNAL"


MESSAGES = {
    Code.VALIDATION: "Некорректные поля запроса.",
    Code.EMPTY_BODY: "Пустой запрос.",
    Code.CONSENT_OUTDATED: "Устаревшее согласие. Обновите страницу и согласитесь заново.",
    Code.NO_SESSION: "Войдите в аккаунт.",
    Code.INVALID_CREDENTIALS: "Неверный email или пароль.",
    Code.BAD_ORIGIN: "Недопустимый источник запроса.",
    Code.NOT_FOUND: "Объект не найден или недоступен.",
    Code.METHOD_NOT_ALLOWED: "Метод не поддерживается.",
    Code.EMAIL_TAKEN: "Почта уже занята.",
    Code.NO_MODEL: "Сначала создайте модель.",
    Code.BODY_TOO_LARGE: "Тело запроса слишком большое.",
    Code.UNSUPPORTED_MEDIA_TYPE: "Ожидается application/json.",
    Code.GENERATOR_UNAVAILABLE: "Генератор моделей ещё не подключён.",
    Code.RATE_LIMITED: "Слишком много попыток. Повторите позже.",
    Code.INTERNAL: "Внутренняя ошибка сервера.",
}


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def error_response(
    status_code: int, code: str, message: str | None = None, headers: dict[str, str] | None = None
) -> JSONResponse:
    body = {"message": message or MESSAGES.get(code, "Ошибка запроса."), "code": code}
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def describe_validation_error(exc: RequestValidationError) -> str:
    """Называет только имена полей: значения (в том числе пароль) в ответ не попадают."""
    errors = exc.errors()
    if any(error["type"] == "json_invalid" for error in errors):
        return MALFORMED_JSON
    # loc начинается с "body"; имя поля — последний элемент, а для объединения по edit
    # перед ним стоит номер ветки.
    fields = list(
        dict.fromkeys(
            error["loc"][-1]
            for error in errors
            if len(error["loc"]) > 1 and isinstance(error["loc"][-1], str)
        )
    )
    if not fields:
        return WRONG_SHAPE
    return f"{MESSAGES[Code.VALIDATION]} Проверьте: {', '.join(fields)}."


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.status_code, exc.code, exc.message, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Параметр пути, не прошедший ограничения (например, пустой id), — «не найдено».
        if any(error["loc"][:1] == ("path",) for error in exc.errors()):
            return error_response(404, Code.NOT_FOUND)
        return error_response(400, Code.VALIDATION, describe_validation_error(exc))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # 400 возникает только внутри FastAPI при разборе тела, например для битой UTF-8.
        if exc.status_code == 400:
            return error_response(400, Code.VALIDATION, MALFORMED_JSON)
        known = {404: Code.NOT_FOUND, 405: Code.METHOD_NOT_ALLOWED}
        return error_response(
            exc.status_code, known.get(exc.status_code, "HTTP_ERROR"), headers=exc.headers
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Необработанная ошибка", exc_info=exc)
        return error_response(500, Code.INTERNAL)

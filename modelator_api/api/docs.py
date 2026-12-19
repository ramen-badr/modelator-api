"""Заготовки описания ответов для OpenAPI-документации."""

from typing import Any

from modelator_api.api.schemas import ErrorResponse

#: Заголовок ответа регистрации, входа и выхода; формулировка из контракта.
SET_COOKIE = {
    "description": "HttpOnly, Path=/, SameSite=Strict, Secure при HTTPS. При выходе Max-Age=0.",
    "schema": {"type": "string"},
}
WITH_COOKIE = {"headers": {"Set-Cookie": SET_COOKIE}}


def _error(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


#: Отказы до входа в обработчик: чужой источник, размер и тип тела.
REQUEST_GUARDS = {
    403: _error("Недопустимый источник запроса"),
    413: _error("Тело запроса слишком большое"),
    415: _error("Ожидается application/json"),
}

BAD_REQUEST = _error("Некорректные поля, пустой запрос или устаревшее согласие")
UNAUTHORIZED = _error("Нет действующей сессии или неверные данные входа")
NOT_FOUND = _error("Объект не найден или недоступен")
CONFLICT = _error("Почта занята или отсутствует исходная модель для правки")
GENERATION_FAILED = _error("Генератор не смог выполнить запрос")
NOT_IMPLEMENTED = _error("Генератор моделей ещё не подключён")
RATE_LIMITED = _error("Слишком много попыток. Повторите позже")
INTERNAL = _error("Ошибка сервера")

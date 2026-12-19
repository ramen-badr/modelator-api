"""Общие зависимости обработчиков."""

from typing import Annotated

from fastapi import Depends, Request

from modelator_api.api.errors import ApiError, Code
from modelator_api.config import SESSION_COOKIE, Settings
from modelator_api.security import token_digest
from modelator_api.storage import Store, User


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> Store:
    return request.app.state.store


async def require_user(request: Request) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    store = get_store(request)
    user_id = store.session_owner(token_digest(token)) if token else None
    user = store.get_user(user_id) if user_id is not None else None
    if user is None:
        raise ApiError(401, Code.NO_SESSION)
    return user


#: Пользователь действующей сессии; без неё обработчик отвечает 401 NO_SESSION.
CurrentUser = Annotated[User, Depends(require_user)]

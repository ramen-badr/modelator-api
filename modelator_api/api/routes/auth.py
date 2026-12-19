"""Регистрация, вход и выход."""

from fastapi import APIRouter, Request, Response

from modelator_api.api import docs
from modelator_api.api.deps import get_settings, get_store
from modelator_api.api.errors import ApiError, Code
from modelator_api.api.guards import GuardedRoute
from modelator_api.api.schemas import LoginRequest, LogoutRequest, Profile, RegisterRequest
from modelator_api.config import SESSION_COOKIE
from modelator_api.ratelimit import check_rate_limit
from modelator_api.security import (
    DUMMY_HASH,
    hash_password,
    new_session_token,
    token_digest,
    verify_password,
)
from modelator_api.storage import Consent, EmailTakenError, User, utcnow

router = APIRouter(prefix="/api/auth", tags=["Авторизация"], route_class=GuardedRoute)


def _cookie_is_secure(request: Request) -> bool:
    mode = get_settings(request).cookie_secure
    return mode == "always" or (mode == "auto" and request.url.scheme == "https")


def _start_session(request: Request, response: Response, user: User) -> None:
    """Создаёт новую сессию и ставит cookie; прежняя сессия этого браузера отзывается."""
    settings, store = get_settings(request), get_store(request)
    old_token = request.cookies.get(SESSION_COOKIE)
    if old_token:
        store.delete_session(token_digest(old_token))
    token = new_session_token()
    store.create_session(token_digest(token), user.id, settings.session_ttl_seconds)
    # Иначе сессии тех, кто больше не возвращается, остаются в памяти навсегда.
    store.purge_expired_sessions()
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        secure=_cookie_is_secure(request),
        samesite="strict",
        path="/",
    )


@router.post(
    "/register",
    operation_id="register",
    summary="Регистрация и вход",
    description=(
        "Проверить отдельное согласие, сохранить его текст, версию и серверное время UTC. "
        "Создать сессию."
    ),
    responses={
        200: docs.WITH_COOKIE,
        400: docs.BAD_REQUEST,
        409: docs.CONFLICT,
        429: docs.RATE_LIMITED,
        500: docs.INTERNAL,
        **docs.REQUEST_GUARDS,
    },
)
def register(payload: RegisterRequest, request: Request, response: Response) -> Profile:
    check_rate_limit(request, "register")
    settings, store = get_settings(request), get_store(request)
    if payload.consentVersion != settings.consent_version:
        raise ApiError(400, Code.CONSENT_OUTDATED)
    # Имя из одних пробелов контракт допускает, поэтому оно хранится как есть.
    name = payload.name.strip() or payload.name
    password_hash = hash_password(payload.password.get_secret_value())
    try:
        user = store.create_user(name, payload.email.lower(), password_hash)
    except EmailTakenError as error:
        raise ApiError(409, Code.EMAIL_TAKEN) from error
    store.add_consent(Consent(user.id, settings.consent_version, settings.consent_text, utcnow()))
    _start_session(request, response, user)
    return Profile(name=user.name, email=user.email)


@router.post(
    "/login",
    operation_id="login",
    summary="Вход",
    description="Установить новую cookie сессии.",
    responses={
        200: docs.WITH_COOKIE,
        400: docs.BAD_REQUEST,
        401: docs.UNAUTHORIZED,
        429: docs.RATE_LIMITED,
        500: docs.INTERNAL,
        **docs.REQUEST_GUARDS,
    },
)
def login(payload: LoginRequest, request: Request, response: Response) -> Profile:
    check_rate_limit(request, "login")
    user: User | None = get_store(request).find_user_by_email(payload.email.lower())
    password = payload.password.get_secret_value()
    # При неизвестной почте хеш всё равно проверяется: время ответа не выдаёт аккаунт.
    valid = verify_password(password, user.password_hash if user else DUMMY_HASH)
    if user is None or not valid:
        raise ApiError(401, Code.INVALID_CREDENTIALS)
    _start_session(request, response, user)
    return Profile(name=user.name, email=user.email)


@router.post(
    "/logout",
    operation_id="logout",
    status_code=204,
    summary="Выход",
    description="Фронт отправляет {}. Отозвать сессию и очистить cookie. Повторный выход допустим.",
    responses={
        204: {**docs.WITH_COOKIE, "description": "Сессия закрыта"},
        400: docs.BAD_REQUEST,
        500: docs.INTERNAL,
        **docs.REQUEST_GUARDS,
    },
)
async def logout(request: Request, _payload: LogoutRequest) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        get_store(request).delete_session(token_digest(token))
    response = Response(status_code=204)
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=_cookie_is_secure(request),
        httponly=True,
        samesite="strict",
    )
    return response

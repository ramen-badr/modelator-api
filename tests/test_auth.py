import re

import pytest
from fastapi.testclient import TestClient

from modelator_api.config import CONSENT_TEXTS
from modelator_api.main import create_app
from modelator_api.security import hash_password, token_digest, verify_password
from tests.conftest import EMAIL, PASSWORD, REGISTER, make_settings, register

LOGIN = {"email": EMAIL, "password": PASSWORD}
PROFILE = {"name": "Тимофей", "email": EMAIL}


def cookie_flags(response) -> str:
    """Атрибуты Set-Cookie в нижнем регистре, значение токена скрыто."""
    header = response.headers["set-cookie"]
    return re.sub(r"modelator_sid=[^;]+", "modelator_sid=<токен>", header).lower()


def test_password_hash_is_salted_and_verifiable():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second, "соль случайна"
    assert PASSWORD not in first
    assert verify_password(PASSWORD, first)
    assert not verify_password("Wrong-2026!", first)
    assert not verify_password(PASSWORD, first.split("$")[0] + "$00"), (
        "повреждённый хеш не проходит"
    )


def test_register_returns_profile(client):
    response = client.post("/api/auth/register", json=REGISTER)
    assert response.status_code == 200, response.text
    assert response.json() == PROFILE
    assert PASSWORD not in response.text


def test_register_cookie_flags(client):
    flags = cookie_flags(client.post("/api/auth/register", json=REGISTER))
    assert "modelator_sid=<токен>" in flags
    for attribute in ("httponly", "path=/", "samesite=strict"):
        assert attribute in flags, attribute
    assert "max-age" not in flags, "по контракту срок у cookie появляется только при выходе"
    assert "secure" not in flags
    assert client.get("/api/models").status_code == 200, "cookie даёт доступ к закрытым методам"


def test_register_secure_cookie_when_requested(build):
    flags = cookie_flags(build(cookie_secure="always").post("/api/auth/register", json=REGISTER))
    assert "secure" in flags


def test_cookie_is_secure_over_https():
    """Secure при HTTPS — так описан заголовок Set-Cookie в контракте."""
    client = TestClient(create_app(make_settings()), base_url="https://testserver")
    assert "secure" in cookie_flags(client.post("/api/auth/register", json=REGISTER))
    assert "secure" in cookie_flags(client.post("/api/auth/logout", json={}))


def test_register_normalizes_email_and_name(client):
    response = client.post(
        "/api/auth/register", json={**REGISTER, "name": "  Тимофей  ", "email": EMAIL.upper()}
    )
    assert response.json() == PROFILE
    assert client.post("/api/auth/login", json=LOGIN).status_code == 200


def test_register_duplicate_email(user):
    response = user.post("/api/auth/register", json={**REGISTER, "name": "Другой"})
    assert response.status_code == 409
    assert response.json() == {"message": "Почта уже занята.", "code": "EMAIL_TAKEN"}


def test_register_requires_actual_consent(client):
    base = {"name": "Тимофей", "email": EMAIL, "password": PASSWORD}
    cases = [
        ((400, "VALIDATION_ERROR"), {**base, "consent": False, "consentVersion": "demo-2"}),
        ((400, "VALIDATION_ERROR"), {**base, "consent": True}),
        ((400, "CONSENT_OUTDATED"), {**base, "consent": True, "consentVersion": "demo-1"}),
    ]
    for expected, body in cases:
        response = client.post("/api/auth/register", json=body)
        assert (response.status_code, response.json()["code"]) == expected, body
    store = client.app.state.store
    assert store.find_user_by_email(EMAIL) is None, "без согласия аккаунт не создаётся"


def test_register_keeps_whitespace_only_name(client):
    """Контракт допускает любую строку 1–40 символов: имя из пробелов принимается как есть."""
    response = client.post("/api/auth/register", json={**REGISTER, "name": "   "})
    assert (response.status_code, response.json()) == (200, {**PROFILE, "name": "   "})


def test_register_invalid_fields(client):
    invalid = {"password": "short", "name": "x" * 41, "consent": 1}
    for field, value in invalid.items():
        response = client.post("/api/auth/register", json={**REGISTER, field: value})
        error = response.json()
        assert (response.status_code, error["code"]) == (400, "VALIDATION_ERROR"), field
        assert field in error["message"], field
        assert PASSWORD not in error["message"], field


@pytest.mark.parametrize(
    "address",
    ["0@0.test", "user@localhost", "user@[127.0.0.1]", EMAIL, EMAIL.replace("user", "юзер")],
)
def test_register_accepts_any_syntactically_valid_email(client, address):
    """Контракт требует только format: email (RFC 5322), без проверки существования домена."""
    response = client.post("/api/auth/register", json={**REGISTER, "email": address})
    assert response.status_code == 200, address
    assert response.json()["email"] == address


@pytest.mark.parametrize(
    "address",
    [
        "plainaddress",
        EMAIL.replace("user", ""),
        EMAIL.replace("example", ""),
        EMAIL.replace("@", "@@"),
        EMAIL.replace("example", "name.."),
        EMAIL.replace("user", "two words"),
    ],
)
def test_register_rejects_malformed_email(client, address):
    response = client.post("/api/auth/register", json={**REGISTER, "email": address})
    assert response.status_code == 400, address
    assert "email" in response.json()["message"], address


def test_register_accepts_boundary_lengths(client):
    longest = {**REGISTER, "name": "Я" * 40, "password": "Д" * 128}
    response = client.post("/api/auth/register", json=longest)
    assert response.status_code == 200, response.text
    assert (
        client.post("/api/auth/login", json={"email": EMAIL, "password": "Д" * 128}).status_code
        == 200
    )


def test_login_sets_new_cookie_and_revokes_old(user):
    old_token = user.cookies["modelator_sid"]
    response = user.post("/api/auth/login", json=LOGIN)
    assert (response.status_code, response.json()) == (200, PROFILE)
    assert user.cookies["modelator_sid"] != old_token

    previous = TestClient(user.app, cookies={"modelator_sid": old_token})
    assert previous.get("/api/models").status_code == 401
    assert user.get("/api/models").status_code == 200
    # В памяти хранится только хеш токена, самого токена там нет.
    assert list(user.app.state.store._sessions) == [token_digest(user.cookies["modelator_sid"])]


def test_login_same_error_for_wrong_password_and_unknown_email(user):
    wrong = user.post("/api/auth/login", json={**LOGIN, "password": "Wrong-2026!"})
    unknown = user.post("/api/auth/login", json={**LOGIN, "email": EMAIL.replace("user", "nobody")})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json() == {
        "message": "Неверный email или пароль.",
        "code": "INVALID_CREDENTIALS",
    }


def test_logout_revokes_session_and_is_repeatable(user):
    first = user.post("/api/auth/logout", json={})
    assert (first.status_code, first.content) == (204, b"")
    flags = cookie_flags(first)
    for attribute in ("max-age=0", "httponly", "samesite=strict"):
        assert attribute in flags, attribute

    assert user.get("/api/models").status_code == 401
    assert user.post("/api/auth/logout", json={}).status_code == 204, "повторный выход допустим"


def test_consent_record_keeps_text_version_and_utc_time(user):
    (consent,) = user.app.state.store._consents
    assert (consent.version, consent.text) == ("demo-2", CONSENT_TEXTS["demo-2"])
    assert consent.accepted_at.utcoffset().total_seconds() == 0
    assert consent.accepted_at.tzinfo is not None


def test_expired_session_is_rejected_and_purged(user):
    user.app.state.settings.session_ttl_seconds = 0  # новая сессия истекает сразу
    assert user.post("/api/auth/login", json=LOGIN).status_code == 200
    assert user.get("/api/models").status_code == 401
    assert user.app.state.store._sessions == {}, "истёкшие сессии не должны оставаться в памяти"


@pytest.mark.parametrize("action, allowed_status", [("register", 409), ("login", 200)])
def test_rate_limit(build, action, allowed_status):
    client = build(rate_limit_attempts=2, rate_limit_window_seconds=60)
    register(client)  # для register это уже первая попытка, для login лимит не затронут
    body = REGISTER if action == "register" else LOGIN
    attempts = 1 if action == "register" else 2
    for _ in range(attempts):
        assert client.post(f"/api/auth/{action}", json=body).status_code == allowed_status

    blocked = client.post(f"/api/auth/{action}", json=body)
    assert blocked.status_code == 429
    assert blocked.json() == {
        "message": "Слишком много попыток. Повторите позже.",
        "code": "RATE_LIMITED",
    }
    assert 1 <= int(blocked.headers["retry-after"]) <= 60

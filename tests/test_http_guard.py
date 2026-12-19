"""Общие проверки запросов, которые выполняются до обработчика."""

import json
import re

from modelator_api.security import token_digest
from tests.conftest import EMAIL, PASSWORD, REGISTER

JSON = {"Content-Type": "application/json"}
BAD_ORIGIN = {"message": "Недопустимый источник запроса.", "code": "BAD_ORIGIN"}
NOT_JSON = {"message": "Ожидается application/json.", "code": "UNSUPPORTED_MEDIA_TYPE"}
MALFORMED_BODY = {
    "message": "Тело запроса должно быть корректным JSON-объектом.",
    "code": "VALIDATION_ERROR",
}
WRONG_SHAPE = {
    "message": "Некорректная структура запроса: проверьте набор полей.",
    "code": "VALIDATION_ERROR",
}


def test_foreign_origin_is_rejected(client):
    response = client.post(
        "/api/auth/register", json=REGISTER, headers={"Origin": "https://evil.example"}
    )
    assert (response.status_code, response.json()) == (403, BAD_ORIGIN)


def test_cross_site_fetch_metadata_without_origin_is_rejected(client):
    response = client.post(
        "/api/auth/register", json=REGISTER, headers={"Sec-Fetch-Site": "cross-site"}
    )
    assert (response.status_code, response.json()) == (403, BAD_ORIGIN)


def test_same_origin_comparison_uses_scheme_host_and_port(client):
    """Порт по умолчанию в Origin можно опустить, другое всё даёт 403."""
    cases = [
        ("http://testserver", "testserver:80", 200),
        ("http://testserver:80", "testserver", 200),
        ("https://testserver", "testserver", 403),
        ("http://testserver:8080", "testserver", 403),
        ("http://evil.example", "testserver", 403),
        ("null", "testserver", 403),
    ]
    for index, (origin, host, expected) in enumerate(cases):
        body = {**REGISTER, "email": EMAIL.replace("user", f"user{index}")}
        response = client.post(
            "/api/auth/register", json=body, headers={"Origin": origin, "Host": host}
        )
        assert response.status_code == expected, (origin, host)


def test_allowed_origins_pass(build):
    client = build(allowed_origins=["http://localhost:5173/"])
    response = client.post(
        "/api/auth/register", json=REGISTER, headers={"Origin": "HTTP://LOCALHOST:5173"}
    )
    assert response.status_code == 200


def test_get_is_not_blocked_by_origin(user):
    response = user.get("/api/models", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200


def test_body_too_large_by_content_length(build):
    response = build(max_body_bytes=1024).post(
        "/api/auth/register", content=b"x" * 1025, headers=JSON
    )
    assert response.status_code == 413
    assert response.json()["code"] == "BODY_TOO_LARGE"


def test_body_too_large_without_content_length(build):
    chunks = iter([b'{"pad": "' + b"x" * 600, b"x" * 600 + b'"}'])
    response = build(max_body_bytes=1024).post("/api/auth/register", content=chunks, headers=JSON)
    assert (response.status_code, response.json()["code"]) == (413, "BODY_TOO_LARGE")


def test_wrong_content_type(client):
    for content_type in (
        "text/plain",
        "multipart/form-data; boundary=x",
        "application/x-www-form-urlencoded",
    ):
        response = client.post(
            "/api/auth/register", content=b"{}", headers={"Content-Type": content_type}
        )
        assert (response.status_code, response.json()) == (415, NOT_JSON), content_type
    assert client.post("/api/auth/register", content=b"{}").status_code == 415


def test_json_content_type_ignores_case_and_parameters(client):
    response = client.post(
        "/api/auth/register",
        content=json.dumps(REGISTER).encode(),
        headers={"Content-Type": "APPLICATION/JSON; charset=UTF-8"},
    )
    assert response.status_code == 200


def test_empty_body(client):
    response = client.post("/api/auth/register", content=b"  ", headers=JSON)
    assert (response.status_code, response.json()) == (
        400,
        {"message": "Пустой запрос.", "code": "EMPTY_BODY"},
    )


def test_malformed_json(client):
    for content in (b"{not json", b'{"name":"\xff\xfe"}'):
        response = client.post("/api/auth/register", content=content, headers=JSON)
        assert (response.status_code, response.json()) == (400, MALFORMED_BODY), content


def test_body_is_not_an_object(client):
    for content in (b"[1, 2]", b'"string"', b"null", b"1"):
        response = client.post("/api/auth/register", content=content, headers=JSON)
        assert (response.status_code, response.json()) == (400, WRONG_SHAPE), content


def test_unknown_fields_are_ignored(client):
    response = client.post("/api/auth/register", json={**REGISTER, "extra": "ignored"})
    assert response.status_code == 200


def test_protected_endpoints_require_session(client):
    requests = [
        ("get", "/api/models", None),
        ("get", "/api/model/current", None),
        ("post", "/api/model/current", {"id": "m1"}),
        ("post", "/api/process", {"prompt": "Маг с посохом", "edit": False}),
        ("get", "/api/files/m1.3mf", None),
    ]
    for method, path, body in requests:
        response = client.request(method, path, json=body)
        assert response.status_code == 401, path
        assert response.json() == {"message": "Войдите в аккаунт.", "code": "NO_SESSION"}, path


def test_undeclared_method_or_path_is_answered_by_router(client):
    """Неописанный метод или путь даёт 405/404 раньше общих проверок запроса."""
    cases = [
        ("QUERY", "/api/models", {"Origin": "https://evil.example"}, 405),
        ("PUT", "/api/models", {"Content-Type": "text/plain"}, 405),
        ("POST", "/api/unknown", {"Origin": "https://evil.example", **JSON}, 404),
    ]
    codes = {405: "METHOD_NOT_ALLOWED", 404: "NOT_FOUND"}
    for method, path, headers, expected in cases:
        response = client.request(method, path, content=b" ", headers=headers)
        assert (response.status_code, response.json()["code"]) == (expected, codes[expected]), (
            method,
            path,
        )


def test_rejection_order(client):
    """Порядок отказов: 403, 413, 415, 400 (пустое тело), 401, 400 (некорректные поля)."""
    cases = [
        (b"x" * 70000, {"Origin": "https://evil.example", **JSON}, 403),
        (b"x" * 70000, {"Content-Type": "text/plain"}, 413),
        (b" ", {"Content-Type": "text/plain"}, 415),
        (b" ", JSON, 400),
    ]
    for content, headers, expected in cases:
        response = client.post("/api/auth/register", content=content, headers=headers)
        assert response.status_code == expected, headers
    assert (
        client.post("/api/auth/register", content=b" ", headers=JSON).json()["code"] == "EMPTY_BODY"
    )
    assert client.post("/api/model/current", content=b" ", headers=JSON).status_code == 400
    assert client.post("/api/model/current", json={"id": 5}).status_code == 401


#: Все маршруты контракта и типовые ошибки: (метод, путь, параметры, ожидаемый код).
#: Коды указаны для вошедшего пользователя; выход стоит последним, он закрывает сессию.
SWEEP = [
    ("post", "/api/auth/register", {"json": REGISTER}, 409),
    ("post", "/api/auth/login", {"json": {"email": EMAIL, "password": PASSWORD}}, 200),
    ("get", "/api/models", {}, 200),
    ("get", "/api/model/current", {}, 204),
    ("post", "/api/process", {"json": {"prompt": "Маг с посохом", "edit": False}}, 200),
    ("post", "/api/process", {"json": {"prompt": "Правка", "edit": True}}, 400),
    ("post", "/api/process", {"json": {"prompt": "Правка", "edit": True, "modelId": "m999"}}, 409),
    ("post", "/api/model/current", {"json": {"id": "m1"}}, 200),
    ("post", "/api/model/current", {"json": {"id": "m999"}}, 404),
    ("get", "/api/files/m1.3mf", {}, 200),
    ("get", "/api/files/current.3mf", {}, 200),
    ("get", "/api/files/m999.3mf", {}, 404),
    ("post", "/api/auth/login", {"json": {"email": EMAIL, "password": "Wrong-2026!"}}, 401),
    ("post", "/api/auth/register", {"json": {}}, 400),
    ("post", "/api/auth/register", {"content": b" ", "headers": JSON}, 400),
    ("post", "/api/auth/register", {"content": b"x" * 70000, "headers": JSON}, 413),
    (
        "post",
        "/api/auth/register",
        {"content": b"{}", "headers": {"Content-Type": "text/plain"}},
        415,
    ),
    (
        "post",
        "/api/auth/register",
        {"json": REGISTER, "headers": {"Origin": "https://evil.example"}},
        403,
    ),
    ("get", "/api/unknown", {}, 404),
    ("put", "/api/models", {"content": b"{}", "headers": JSON}, 405),
    ("post", "/api/auth/logout", {"json": {}}, 204),
    ("get", "/api/models", {}, 401),
]


def test_every_response_follows_contract(user):
    """Развёртка по всем маршрутам: код ответа, Cache-Control и отсутствие секретов в JSON."""
    token = user.cookies["modelator_sid"]
    stored = user.app.state.store.find_user_by_email(EMAIL).password_hash
    secrets = {PASSWORD, token, token_digest(token), stored, *stored.split("$")}
    responses = []
    for method, path, kwargs, expected in SWEEP:
        response = user.request(method, path, **kwargs)
        assert response.status_code == expected, f"{method.upper()} {path}: {response.text[:200]}"
        assert response.headers["cache-control"] == "private, no-store", f"{method.upper()} {path}"
        if expected == 204:
            assert response.content == b""
        elif "/api/files/" not in path:
            assert response.headers["content-type"].startswith("application/json"), path
            if expected >= 400:
                assert set(response.json()) == {"message", "code"}, path
        issued = re.findall(r"modelator_sid=([^;\s]+)", response.headers.get("set-cookie", ""))
        secrets.update(issued)
        responses.append(response)

    for response in responses:
        for secret in filter(lambda value: len(value) > 8, secrets):
            assert secret not in response.text, (
                f"{response.request.method} {response.request.url.path}"
            )

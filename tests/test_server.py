"""Сквозной сценарий на настоящем uvicorn: HTTP поверх TCP, а не тестовый клиент.

Сервер поднимается внутри процесса pytest на свободном порту и останавливается сам.
Сценарий выполняется дважды: с тестовым генератором и с заглушкой.
"""

import threading
import time

import httpx
import pytest
import uvicorn

from modelator_api.main import create_app
from tests.conftest import EMAIL, REGISTER, make_settings

CREATE = {"prompt": "Маг с посохом", "edit": False}
EDIT = {"prompt": "Сделай посох короче", "edit": True, "modelId": "m1"}


@pytest.fixture(scope="module", params=["mock", "stub"])
def server(request):
    """Адрес сервера и режим генератора: ("http://127.0.0.1:<порт>", "mock" | "stub")."""
    config = uvicorn.Config(
        create_app(make_settings(generator=request.param)),
        host="127.0.0.1",
        port=0,
        log_level="warning",
    )
    instance = uvicorn.Server(config)
    thread = threading.Thread(target=instance.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not instance.started and time.monotonic() < deadline:
        time.sleep(0.01)
    assert instance.started, "сервер не стартовал"
    port = instance.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}", request.param
    instance.should_exit = True
    thread.join(timeout=5)


def http(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, headers={"Content-Type": "application/json"})


def test_scenario_over_real_http(server):
    base_url, mode = server
    with http(base_url) as client:
        response = client.post("/api/auth/register", json=REGISTER)
        assert response.status_code == 200, response.text
        assert response.json() == {"name": "Тимофей", "email": EMAIL}
        cookie = response.headers["set-cookie"]
        for attribute in ("HttpOnly", "Path=/", "SameSite=strict"):
            assert attribute in cookie, cookie

        assert client.get("/api/models").json() == []
        empty = client.get("/api/model/current")
        assert (empty.status_code, empty.content) == (204, b"")

        created = client.post("/api/process", json=CREATE)
        assert created.headers["cache-control"] == "private, no-store"
        if mode == "stub":
            assert created.status_code == 501, created.text
            assert created.json()["code"] == "GENERATOR_UNAVAILABLE"
            assert client.get("/api/models").json() == []
        else:
            assert created.status_code == 200, created.text
            first = created.json()
            assert (first["id"], first["parentId"], first["title"]) == (
                "m1",
                None,
                CREATE["prompt"],
            )

            edited = client.post("/api/process", json=EDIT).json()
            assert (edited["id"], edited["parentId"], edited["title"]) == (
                "m2",
                "m1",
                first["title"],
            )
            listed = client.get("/api/models").json()
            assert [model["id"] for model in listed] == ["m2", "m1"]

            file = client.get("/api/files/current.3mf")
            assert file.status_code == 200
            assert file.headers["content-type"].startswith("model/3mf")
            assert file.headers["content-disposition"] == 'attachment; filename="m2.3mf"'
            assert file.content.startswith(b"PK\x03\x04")
            assert client.post("/api/model/current", json={"id": "m1"}).json()["id"] == "m1"
            assert (
                client.get("/api/files/current.3mf").content
                == client.get("/api/files/m1.3mf").content
            )

        logout = client.post("/api/auth/logout", json={})
        assert logout.status_code == 204 and "Max-Age=0" in logout.headers["set-cookie"]
        assert client.get("/api/models").status_code == 401


def test_chunked_body_over_limit_is_rejected(server):
    """Тело без Content-Length идёт кусками; проверка на настоящем TCP-соединении."""
    base_url, _ = server
    with http(base_url) as client:
        chunks = iter([b'{"pad": "' + b"x" * 40000, b"x" * 40000 + b'"}'])
        response = client.post("/api/auth/register", content=chunks)
    assert (response.status_code, response.json()["code"]) == (413, "BODY_TOO_LARGE")


def test_docs_are_served(server):
    base_url, _ = server
    with http(base_url) as client:
        assert client.get("/docs").status_code == 200
        served = client.get("/openapi.json").json()
    assert served == create_app(make_settings()).openapi()

"""Параллельные запросы: хранилище общее для всех потоков, в которых работают обработчики."""

import threading

from fastapi.testclient import TestClient

from modelator_api.main import create_app
from tests.conftest import REGISTER, create, make_settings, register


def run_in_parallel(count: int, action) -> list:
    """Запускает count потоков, которые одновременно выполняют action(i)."""
    barrier = threading.Barrier(count)
    results, errors = [None] * count, []

    def worker(index: int) -> None:
        try:
            barrier.wait()
            results[index] = action(index)
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors, errors
    return results


def test_parallel_registrations_of_one_email_create_one_account():
    app = create_app(make_settings())

    def attempt(_: int) -> int:
        return TestClient(app).post("/api/auth/register", json=REGISTER).status_code

    statuses = run_in_parallel(8, attempt)
    assert sorted(statuses) == [200] + [409] * 7
    assert len(app.state.store._users) == 1


def test_parallel_creates_get_unique_ids_in_order(user):
    results = run_in_parallel(12, lambda index: create(user, f"Модель {index}")["id"])
    created = sorted(results, key=lambda model_id: int(model_id[1:]))
    assert created == [f"m{number}" for number in range(1, 13)]
    listed = [model["id"] for model in user.get("/api/models").json()]
    assert sorted(listed, key=lambda model_id: int(model_id[1:])) == created
    assert user.get("/api/model/current").json()["id"] in created


def test_parallel_sessions_keep_users_apart(build):
    """Каждый поток работает от своего аккаунта и видит только свои версии."""
    app = create_app(make_settings())
    clients = [TestClient(app) for _ in range(6)]
    for index, client in enumerate(clients):
        register(client, email=REGISTER["email"].replace("user", f"user{index}"))

    run_in_parallel(6, lambda index: create(clients[index], f"Модель {index}"))
    for index, client in enumerate(clients):
        (only,) = client.get("/api/models").json()
        assert only["title"] == f"Модель {index}"

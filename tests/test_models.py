from datetime import datetime

from fastapi.testclient import TestClient

from modelator_api.generation.mock import MockGenerator
from modelator_api.generation.ports import GeneratedModel, GeneratorError
from modelator_api.main import create_app
from tests.conftest import create, make_settings, register

EDIT = {"prompt": "Сделать посох короче", "edit": True}
CREATE = {"prompt": "Маг с посохом", "edit": False}
NO_MODEL = {"message": "Сначала создайте модель.", "code": "NO_MODEL"}
NOT_FOUND = {"message": "Объект не найден или недоступен.", "code": "NOT_FOUND"}


class FailingGenerator:
    def process(self, prompt, current_model=None):
        raise GeneratorError("Черенок вне зоны стыка", "EMPTY_BUFFER")


class RecordingGenerator:
    """Запоминает аргументы вызовов и ведёт себя как тестовый генератор."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, bytes | None]] = []

    def process(self, prompt, current_model=None):
        self.calls.append((prompt, current_model))
        return MockGenerator().process(prompt, current_model)


class BrokenGenerator:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def process(self, prompt, current_model=None):
        return GeneratedModel(file=self.data, message="не должно сохраниться")


class ExplodingGenerator:
    def process(self, prompt, current_model=None):
        raise RuntimeError("сбой внутри агента")


def test_empty_library(user):
    assert user.get("/api/models").json() == []
    current = user.get("/api/model/current")
    assert (current.status_code, current.content) == (204, b"")


def test_create_returns_result(user):
    result = create(user, "Маг с посохом")
    assert result["id"] == "m1", "нумерация версий начинается с m1 и не зависит от аккаунтов"
    assert set(result) == {"id", "title", "fileUrl", "createdAt", "parentId", "message"}
    assert result["title"] == "Маг с посохом"
    assert result["fileUrl"] == f"/api/files/{result['id']}.3mf"
    assert result["parentId"] is None
    assert result["message"]
    assert result["createdAt"].endswith("Z"), "время в UTC"
    assert datetime.fromisoformat(result["createdAt"])


def test_prompt_length_limit_is_inclusive(user):
    prompt = "Я" * 500
    assert create(user, prompt)["title"] == prompt
    too_long = user.post("/api/process", json={"prompt": prompt + "Я", "edit": False})
    assert (too_long.status_code, too_long.json()["code"]) == (400, "VALIDATION_ERROR")


def test_created_model_is_current_and_listed_without_message(user):
    result = create(user)
    assert user.get("/api/model/current").json() == result
    assert user.get("/api/models").json() == [
        {key: value for key, value in result.items() if key != "message"}
    ]


def test_edit_creates_new_version_and_keeps_source(user):
    first = create(user)
    second = user.post("/api/process", json={**EDIT, "modelId": first["id"]})
    assert second.status_code == 200, second.text
    edited = second.json()
    assert edited["id"] != first["id"]
    assert edited["parentId"] == first["id"]
    assert edited["title"] == first["title"], "правка наследует заголовок исходной версии"
    assert user.get("/api/model/current").json() == edited
    assert [model["id"] for model in user.get("/api/models").json()] == [edited["id"], first["id"]]
    assert user.get(first["fileUrl"]).status_code == 200, "исходник остаётся доступным"


def test_generator_receives_stripped_prompt_and_source_3mf(user):
    recorder = RecordingGenerator()
    user.app.state.generator = recorder
    first = create(user, "  Маг с посохом  ")
    user.post("/api/process", json={**EDIT, "modelId": first["id"]})
    create(user, "Новая модель")

    source = user.get(first["fileUrl"]).content
    assert recorder.calls == [
        ("Маг с посохом", None),
        (EDIT["prompt"], source),
        ("Новая модель", None),
    ]


def test_foreign_model_is_invisible_to_another_user(user, stranger):
    own = create(user, "Своя")
    foreign = create(stranger, "Чужая")
    assert foreign["id"] != own["id"]

    edit = user.post("/api/process", json={**EDIT, "modelId": foreign["id"]})
    assert (edit.status_code, edit.json()) == (409, NO_MODEL)

    select = user.post("/api/model/current", json={"id": foreign["id"]})
    assert (select.status_code, select.json()) == (404, NOT_FOUND)

    assert user.get(foreign["fileUrl"]).status_code == 404
    assert stranger.get(foreign["fileUrl"]).status_code == 200
    assert [model["id"] for model in user.get("/api/models").json()] == [own["id"]]
    assert user.get("/api/model/current").json()["id"] == own["id"]


def test_edit_of_missing_model_is_409(user):
    response = user.post("/api/process", json={**EDIT, "modelId": "m999"})
    assert (response.status_code, response.json()) == (409, NO_MODEL)
    assert user.get("/api/model/current").status_code == 204


def test_failed_edit_changes_nothing(user):
    first = create(user)
    user.app.state.generator = FailingGenerator()
    response = user.post("/api/process", json={**EDIT, "modelId": first["id"]})
    assert (response.status_code, response.json()) == (
        422,
        {"message": "Черенок вне зоны стыка", "code": "EMPTY_BUFFER"},
    )
    assert user.get("/api/model/current").json() == first
    assert len(user.get("/api/models").json()) == 1


def test_output_that_is_not_3mf_is_not_saved(user):
    user.app.state.generator = BrokenGenerator(b"not a 3mf")
    response = user.post("/api/process", json=CREATE)
    assert (response.status_code, response.json()) == (
        422,
        {
            "message": "Генератор вернул файл, который не является 3MF.",
            "code": "EXPORT_FAILED",
        },
    )
    assert user.get("/api/models").json() == []


def test_oversized_output_is_not_saved(build):
    client = build(max_model_bytes=1024)
    register(client)
    client.app.state.generator = BrokenGenerator(b"PK\x03\x04" + b"x" * 2000)
    response = client.post("/api/process", json=CREATE)
    assert (response.status_code, response.json()) == (
        422,
        {"message": "Файл модели больше лимита.", "code": "EXPORT_FAILED"},
    )
    assert client.get("/api/models").json() == []


def test_unexpected_generator_failure_is_500_and_leaks_nothing(caplog):
    app = create_app(make_settings())
    app.state.generator = ExplodingGenerator()
    client = TestClient(app, raise_server_exceptions=False)
    register(client)

    response = client.post("/api/process", json=CREATE)
    assert (response.status_code, response.json()) == (
        500,
        {"message": "Внутренняя ошибка сервера.", "code": "INTERNAL"},
    )
    assert "сбой внутри агента" not in response.text
    assert "Необработанная ошибка" in caplog.text
    assert client.get("/api/models").json() == []


def test_process_validation(user):
    recorder = RecordingGenerator()
    user.app.state.generator = recorder
    bodies = [
        {"prompt": "Маг с посохом"},
        {"prompt": "Маг с посохом", "edit": True},
        {"prompt": "   ", "edit": False},
        {"prompt": "x" * 501, "edit": False},
        {"prompt": 123, "edit": False},
        {"prompt": "Маг с посохом", "edit": "false"},
        {"prompt": "Лопата", "edit": 0},  # числа не заменяют false и true
        {"prompt": "Укороти черенок", "edit": 1, "modelId": "m1"},
    ]
    for body in bodies:
        response = user.post("/api/process", json=body)
        assert (response.status_code, response.json()["code"]) == (400, "VALIDATION_ERROR"), body
    assert recorder.calls == [], "пустое или неверное описание не доходит до генератора"
    assert user.get("/api/models").json() == []


def test_select_makes_version_current_without_copy(user):
    first = create(user, "Первая")
    second = create(user, "Вторая")
    assert user.get("/api/model/current").json()["id"] == second["id"]

    response = user.post("/api/model/current", json={"id": first["id"]})
    assert (response.status_code, response.json()) == (200, first)
    assert user.get("/api/model/current").json() == first
    assert len(user.get("/api/models").json()) == 2, "копии создаваться не должно"


def test_select_unknown_model_is_404(user):
    first = create(user)
    for model_id in ("m999", first["id"] + "x"):
        response = user.post("/api/model/current", json={"id": model_id})
        assert (response.status_code, response.json()) == (404, NOT_FOUND), model_id
    assert user.get("/api/model/current").json()["id"] == first["id"]


def test_select_validation(user):
    assert user.post("/api/model/current", json={}).status_code == 400
    assert user.post("/api/model/current", json={"id": 5}).status_code == 400


def test_download_returns_3mf(user):
    result = create(user)
    response = user.get(result["fileUrl"])
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("model/3mf")
    assert response.headers["content-disposition"] == f'attachment; filename="{result["id"]}.3mf"'
    assert response.content == MockGenerator().process("Маг с посохом").file, (
        "байт в байт как от генератора"
    )


def test_download_current_alias_follows_selection(user):
    first = create(user, "Первая")
    second = create(user, "Вторая")
    assert user.get("/api/files/current.3mf").content == user.get(second["fileUrl"]).content

    user.post("/api/model/current", json={"id": first["id"]})
    assert user.get("/api/files/current.3mf").content == user.get(first["fileUrl"]).content


def test_download_unknown_or_absent_current_is_404(user):
    for path in ("/api/files/m999.3mf", "/api/files/.3mf"):
        response = user.get(path)
        assert (response.status_code, response.json()) == (404, NOT_FOUND), path
    response = user.get("/api/files/current.3mf")
    assert (response.status_code, response.json()) == (404, NOT_FOUND)

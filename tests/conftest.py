import pytest
from fastapi.testclient import TestClient

from modelator_api.config import Settings
from modelator_api.main import create_app

PASSWORD = "Example-2026!"
EMAIL = "user@example.com"
REGISTER = {
    "name": "Тимофей",
    "email": EMAIL,
    "password": PASSWORD,
    "consent": True,
    "consentVersion": "demo-2",
}


def make_settings(**overrides) -> Settings:
    """Настройки тестов изолированы от .env и окружения; генератор — тестовый."""
    options = {"generator": "mock", "rate_limit_attempts": 100, "_env_file": None}
    return Settings(**{**options, **overrides})


def register(client: TestClient, **overrides) -> None:
    response = client.post("/api/auth/register", json={**REGISTER, **overrides})
    assert response.status_code == 200, response.text


def create(client: TestClient, prompt: str = "Маг с посохом") -> dict:
    response = client.post("/api/process", json={"prompt": prompt, "edit": False})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def build():
    """Собирает приложение с переопределёнными настройками."""
    return lambda **overrides: TestClient(create_app(make_settings(**overrides)))


@pytest.fixture
def client(build):
    return build()


@pytest.fixture
def user(client):
    """Клиент с зарегистрированным и вошедшим пользователем."""
    register(client)
    return client


@pytest.fixture
def stranger(user):
    """Второй аккаунт в том же приложении: id версий общие, как и на настоящем сервере."""
    other = TestClient(user.app)
    register(other, email=EMAIL.replace("user", "other"))
    return other

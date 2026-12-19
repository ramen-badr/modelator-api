"""Хранилище в памяти процесса: аккаунты, сессии, согласия и версии моделей.

Перезапуск процесса стирает все данные. Обработчики выполняются и в цикле событий, и в потоках
пула, поэтому каждая операция защищена общим замком.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import RLock


def utcnow() -> datetime:
    return datetime.now(UTC)


class EmailTakenError(Exception):
    """Почта уже зарегистрирована."""


@dataclass(frozen=True)
class User:
    id: int
    name: str
    email: str
    password_hash: str


@dataclass(frozen=True)
class Consent:
    user_id: int
    version: str
    text: str
    accepted_at: datetime


@dataclass(frozen=True)
class ModelVersion:
    """Неизменяемая версия модели. Правка всегда создаёт новую версию."""

    id: str
    owner_id: int
    title: str
    message: str
    parent_id: str | None
    created_at: datetime
    #: Содержимое 3MF, отдаётся как есть по ссылке /api/files/{id}.3mf.
    data: bytes


class Store:
    def __init__(self) -> None:
        self._lock = RLock()
        self._user_seq = 0
        self._model_seq = 0
        self._users: dict[int, User] = {}
        self._users_by_email: dict[str, User] = {}
        #: хеш токена -> (user_id, момент истечения)
        self._sessions: dict[str, tuple[int, datetime]] = {}
        self._consents: list[Consent] = []
        self._models: dict[str, ModelVersion] = {}
        #: версии каждого владельца в порядке появления
        self._history: dict[int, list[ModelVersion]] = {}
        self._current: dict[int, str] = {}

    def create_user(self, name: str, email: str, password_hash: str) -> User:
        with self._lock:
            if email in self._users_by_email:
                raise EmailTakenError(email)
            self._user_seq += 1
            user = User(id=self._user_seq, name=name, email=email, password_hash=password_hash)
            self._users[user.id] = user
            self._users_by_email[email] = user
            return user

    def find_user_by_email(self, email: str) -> User | None:
        with self._lock:
            return self._users_by_email.get(email)

    def get_user(self, user_id: int) -> User | None:
        with self._lock:
            return self._users.get(user_id)

    def add_consent(self, consent: Consent) -> None:
        with self._lock:
            self._consents.append(consent)

    def create_session(self, token_digest: str, user_id: int, ttl_seconds: int) -> None:
        expires_at = utcnow() + timedelta(seconds=ttl_seconds)
        with self._lock:
            self._sessions[token_digest] = (user_id, expires_at)

    def delete_session(self, token_digest: str) -> None:
        with self._lock:
            self._sessions.pop(token_digest, None)

    def session_owner(self, token_digest: str) -> int | None:
        with self._lock:
            session = self._sessions.get(token_digest)
            if session is None or session[1] <= utcnow():
                return None
            return session[0]

    def purge_expired_sessions(self) -> None:
        with self._lock:
            now = utcnow()
            for digest, (_, expires_at) in list(self._sessions.items()):
                if expires_at <= now:
                    del self._sessions[digest]

    def create_model(
        self, owner_id: int, title: str, message: str, parent_id: str | None, data: bytes
    ) -> ModelVersion:
        """Сохраняет версию и делает её текущей для владельца одной операцией."""
        with self._lock:
            self._model_seq += 1
            version = ModelVersion(
                id=f"m{self._model_seq}",
                owner_id=owner_id,
                title=title,
                message=message,
                parent_id=parent_id,
                created_at=utcnow(),
                data=data,
            )
            self._models[version.id] = version
            self._history.setdefault(owner_id, []).append(version)
            self._current[owner_id] = version.id
            return version

    def list_models(self, owner_id: int) -> list[ModelVersion]:
        """Все версии владельца от новых к старым."""
        with self._lock:
            return list(reversed(self._history.get(owner_id, [])))

    def get_model(self, owner_id: int, model_id: str) -> ModelVersion | None:
        """Версия видна только своему владельцу."""
        with self._lock:
            version = self._models.get(model_id)
            return version if version is not None and version.owner_id == owner_id else None

    def get_current(self, owner_id: int) -> ModelVersion | None:
        with self._lock:
            model_id = self._current.get(owner_id)
            return self._models.get(model_id) if model_id is not None else None

    def set_current(self, owner_id: int, model_id: str) -> ModelVersion | None:
        with self._lock:
            version = self.get_model(owner_id, model_id)
            if version is not None:
                self._current[owner_id] = version.id
            return version

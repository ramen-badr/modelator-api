"""Схемы запросов и ответов. Имена полей совпадают с JSON контракта, псевдонимы не нужны."""

import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    model_validator,
)

from modelator_api.storage import ModelVersion

_BOOL_LITERALS = (Literal[True], Literal[False])
#: Синтаксис local-part@domain: без пробелов, ровно один @, метки домена не пустые.
_EMAIL = re.compile(r"[^\s@]+@(?:[^\s@.]+(?:\.[^\s@.]+)*|\[[^\s@\[\]]+\])")


def _email_syntax(value: str) -> str:
    """Контракт требует только format: email, поэтому существование домена не проверяется."""
    if not _EMAIL.fullmatch(value):
        raise ValueError("expected an email address")
    return value


Email = Annotated[str, AfterValidator(_email_syntax), Field(json_schema_extra={"format": "email"})]


class _Request(BaseModel):
    """Тело запроса: строгие типы (JSON уже типизирован), неизвестные поля игнорируются."""

    model_config = ConfigDict(strict=True, extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def _booleans_are_not_numbers(cls, data: object) -> object:
        """Literal[True] принимает 1, а Literal[False] — 0: в Python True == 1."""
        if isinstance(data, dict):
            for name, field in cls.model_fields.items():
                if field.annotation in _BOOL_LITERALS and not isinstance(
                    data.get(name), (bool, type(None))
                ):
                    # Имя поля попадает в loc, иначе ответ не скажет, что исправлять.
                    raise ValidationError.from_exception_data(
                        cls.__name__, [{"type": "bool_type", "loc": (name,), "input": data[name]}]
                    )
        return data


class RegisterRequest(_Request):
    name: str = Field(min_length=1, max_length=40)
    email: Email = Field(max_length=254)
    password: SecretStr = Field(min_length=8, max_length=128)
    consent: Literal[True]
    #: Должна совпадать с актуальной версией на сервере (настройка CONSENT_VERSION).
    consentVersion: str


class LoginRequest(_Request):
    email: Email = Field(max_length=254)
    password: SecretStr = Field(min_length=8, max_length=128)


class LogoutRequest(_Request):
    """Фронт отправляет {}."""


class CreateModelRequest(_Request):
    prompt: str = Field(min_length=1, max_length=500)
    edit: Literal[False]


class EditModelRequest(_Request):
    prompt: str = Field(min_length=1, max_length=500)
    edit: Literal[True]
    modelId: str = Field(min_length=1)


#: Ветка выбирается по полю edit.
GenerateRequest = Annotated[CreateModelRequest | EditModelRequest, Field(discriminator="edit")]


class SelectRequest(_Request):
    id: str = Field(min_length=1)


class Profile(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    email: Email = Field(max_length=254)


class ModelResponse(BaseModel):
    id: str = Field(min_length=1)
    title: str
    fileUrl: str
    createdAt: datetime | None
    parentId: str | None


class ResultResponse(ModelResponse):
    message: str


class ErrorResponse(BaseModel):
    message: str
    code: str | None = None


def to_model(version: ModelVersion) -> ModelResponse:
    return ModelResponse(
        id=version.id,
        title=version.title,
        fileUrl=f"/api/files/{version.id}.3mf",
        createdAt=version.created_at,
        parentId=version.parent_id,
    )


def to_result(version: ModelVersion) -> ResultResponse:
    return ResultResponse(**to_model(version).model_dump(), message=version.message)

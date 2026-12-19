"""Генерация, библиотека версий, текущая модель и скачивание 3MF."""

from typing import Annotated

from fastapi import APIRouter, Path, Request, Response

from modelator_api.api import docs
from modelator_api.api.deps import CurrentUser, get_settings, get_store
from modelator_api.api.errors import ApiError, Code
from modelator_api.api.guards import GuardedRoute
from modelator_api.api.schemas import (
    GenerateRequest,
    ModelResponse,
    ResultResponse,
    SelectRequest,
    to_model,
    to_result,
)
from modelator_api.generation.ports import GeneratorError, GeneratorNotReady
from modelator_api.storage import ModelVersion, User

router = APIRouter(prefix="/api", tags=["Модели"], route_class=GuardedRoute)

_PROTECTED = {401: docs.UNAUTHORIZED, 500: docs.INTERNAL}


def _generate(request: Request, user: User, payload: GenerateRequest) -> ModelVersion:
    """Вызывает генератор и сохраняет новую версию только после успеха."""
    store, settings = get_store(request), get_settings(request)
    parent = None
    if payload.edit:
        parent = store.get_model(user.id, payload.modelId)
        if parent is None:
            raise ApiError(409, Code.NO_MODEL)
    prompt = payload.prompt.strip()
    if not prompt:
        raise ApiError(400, Code.VALIDATION, "Описание модели не может быть пустым.")
    try:
        result = request.app.state.generator.process(prompt, parent.data if parent else None)
    except GeneratorError as error:
        raise ApiError(422, error.code, error.message) from error
    except GeneratorNotReady as error:
        raise ApiError(501, Code.GENERATOR_UNAVAILABLE) from error
    if not result.file.startswith(b"PK\x03\x04"):
        raise ApiError(422, "EXPORT_FAILED", "Генератор вернул файл, который не является 3MF.")
    if len(result.file) > settings.max_model_bytes:
        raise ApiError(422, "EXPORT_FAILED", "Файл модели больше лимита.")
    title = parent.title if parent else prompt
    return store.create_model(
        user.id, title, result.message, parent.id if parent else None, result.file
    )


@router.post(
    "/process",
    operation_id="processModel",
    summary="Создание или правка",
    description=(
        "Синхронно. При edit=true фронт указывает modelId выбранной версии. Проверить "
        "владельца. Сохранить новый файл и сделать его текущим только после успеха. "
        "Исходник оставить доступным."
    ),
    responses={
        400: docs.BAD_REQUEST,
        409: docs.CONFLICT,
        422: docs.GENERATION_FAILED,
        501: docs.NOT_IMPLEMENTED,
        **_PROTECTED,
        **docs.REQUEST_GUARDS,
    },
)
def process_model(payload: GenerateRequest, request: Request, user: CurrentUser) -> ResultResponse:
    return to_result(_generate(request, user, payload))


@router.get(
    "/models",
    operation_id="listModels",
    summary="Мои модели",
    description="Все версии владельца от новых к старым. Пустая библиотека возвращает [].",
    responses=_PROTECTED,
)
async def list_models(request: Request, user: CurrentUser) -> list[ModelResponse]:
    return [to_model(version) for version in get_store(request).list_models(user.id)]


@router.get(
    "/model/current",
    operation_id="currentModel",
    response_model=ResultResponse,
    summary="Восстановление модели",
    description="Вернуть активную версию аккаунта или 204 без тела.",
    responses={204: {"description": "Моделей пока нет"}, **_PROTECTED},
)
async def current_model(request: Request, user: CurrentUser):
    version = get_store(request).get_current(user.id)
    return Response(status_code=204) if version is None else to_result(version)


@router.post(
    "/model/current",
    operation_id="selectModel",
    response_model=ResultResponse,
    summary="Открытие сохранённой версии",
    description="Назначить выбранную версию текущей без вызова ИИ и создания копии.",
    responses={400: docs.BAD_REQUEST, 404: docs.NOT_FOUND, **_PROTECTED, **docs.REQUEST_GUARDS},
)
async def select_model(
    payload: SelectRequest, request: Request, user: CurrentUser
) -> ResultResponse:
    version = get_store(request).set_current(user.id, payload.id)
    if version is None:
        raise ApiError(404, Code.NOT_FOUND)
    return to_result(version)


@router.get(
    "/files/{id}.3mf",
    operation_id="downloadModel",
    summary="Скачивание 3MF",
    description=(
        "Проверить владельца. Вернуть бинарный 3MF, миллиметры, Z вверх. "
        "Content-Disposition: attachment с именем файла. STL строится в браузере."
    ),
    responses={
        200: {"content": {"model/3mf": {"schema": {"type": "string", "format": "binary"}}}},
        404: docs.NOT_FOUND,
        **_PROTECTED,
    },
)
async def download_model(
    request: Request,
    user: CurrentUser,
    id: Annotated[
        str,
        Path(
            min_length=1,
            description="ID версии. Локальный сервер также поддерживает псевдоним current.",
        ),
    ],
) -> Response:
    store = get_store(request)
    version = store.get_current(user.id) if id == "current" else store.get_model(user.id, id)
    if version is None:
        raise ApiError(404, Code.NOT_FOUND)
    return Response(
        content=version.data,
        media_type="model/3mf",
        headers={"Content-Disposition": f'attachment; filename="{version.id}.3mf"'},
    )

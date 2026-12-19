"""Сверка документации сервера с контрактом из tests/contract.py.

Оба документа приводятся к сопоставимому виду и сравниваются целиком: маршруты, идентификаторы
и описания операций, параметры, тела запросов, ответы и заголовки. Отступления перечислены
в DROPPED и STUB_ANSWERS; различия в оформлении (версия OpenAPI 3.1 вместо 3.0, имена схем в
components, теги, примеры значений) на смысл не влияют и не сравниваются.
"""

import json

import pytest

from modelator_api.main import app
from tests.contract import CONTRACT

#: Профиль исключён из API по решению владельца бэкенда.
DROPPED = {("get", "/api/auth/me")}
#: Заглушка генератора отвечает 501; в контракте такого кода нет.
STUB_ANSWERS = {("post", "/api/process"): "501"}


@pytest.fixture(scope="module")
def documents():
    return json.loads(CONTRACT), app.openapi()


def resolve(document: dict, schema: dict) -> dict:
    """Разворачивает $ref в схему из components."""
    while "$ref" in schema:
        schema = document["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def normalize(document: dict, schema: dict, optional: bool = False) -> dict:
    """Оставляет от схемы имена полей, обязательность, типы и ограничения."""
    schema = resolve(document, schema)
    if "oneOf" in schema:
        return {"oneOf": [normalize(document, branch) for branch in schema["oneOf"]]}
    variants = schema.get("anyOf", [])
    if {"type": "null"} in variants:
        # nullable контракта (OpenAPI 3.0) выражено через anyOf с null (OpenAPI 3.1).
        (inner,) = [variant for variant in variants if variant != {"type": "null"}]
        result = normalize(document, inner)
        if not optional:
            result["nullable"] = True
        return result
    if variants:
        return {"anyOf": [normalize(document, variant) for variant in variants]}
    result = {
        key: schema[key]
        for key in ("type", "format", "minLength", "maxLength", "writeOnly", "nullable")
        if key in schema
    }
    if "enum" in schema:
        result["enum"] = schema["enum"]
    if "const" in schema:
        result["enum"] = [schema["const"]]
    if "items" in schema:
        result["items"] = normalize(document, schema["items"])
    if schema.get("properties"):
        required = schema.get("required", [])
        result["required"] = sorted(required)
        result["properties"] = {
            name: normalize(document, prop, optional=name not in required)
            for name, prop in schema["properties"].items()
        }
    return result


def normalize_operation(document: dict, operation: dict) -> dict:
    body = operation.get("requestBody", {})
    request = None
    if body:
        (schema,) = [item["schema"] for item in body["content"].values()]
        request = {"required": body.get("required", False), "schema": normalize(document, schema)}
    responses = {
        status: {
            "description": response["description"],
            "content": {
                media: normalize(document, item["schema"])
                for media, item in response.get("content", {}).items()
            },
            "headers": response.get("headers", {}),
        }
        for status, response in operation["responses"].items()
    }
    parameters = sorted(
        (
            {
                "name": parameter["name"],
                "in": parameter["in"],
                "required": parameter.get("required", False),
                "description": parameter.get("description"),
                "schema": normalize(document, parameter["schema"]),
            }
            for parameter in operation.get("parameters", [])
        ),
        key=lambda parameter: parameter["name"],
    )
    return {
        "operationId": operation["operationId"],
        "summary": operation["summary"],
        "description": operation["description"],
        "public": operation.get("security") == [],
        "parameters": parameters,
        "request": request,
        "responses": responses,
    }


def test_server_documentation_matches_contract(documents):
    contract, actual = documents
    assert actual["info"] == contract["info"]
    assert actual["servers"] == contract["servers"]
    assert actual["security"] == contract["security"]
    assert actual["components"]["securitySchemes"] == contract["components"]["securitySchemes"]
    assert set(actual["paths"]) == set(contract["paths"]) - {path for _, path in DROPPED}

    for path, operations in contract["paths"].items():
        for method, operation in operations.items():
            if (method, path) in DROPPED:
                continue
            mine = normalize_operation(actual, actual["paths"][path][method])
            stub = STUB_ANSWERS.get((method, path))
            if stub:
                assert stub in mine["responses"], "отступление должно действительно существовать"
                del mine["responses"][stub]
            assert mine == normalize_operation(contract, operation), f"{method.upper()} {path}"

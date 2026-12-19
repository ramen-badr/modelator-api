"""Подключение генератора моделей: заглушка, тестовый генератор или адаптер агента.

Интерфейс для адаптера — modelator_api.generation.ports.
"""

from importlib import import_module
from inspect import isclass

from modelator_api.generation.mock import MockGenerator
from modelator_api.generation.ports import GeneratedModel, GeneratorNotReady, ModelGenerator


class StubGenerator:
    def process(self, prompt: str, current_model: bytes | None = None) -> GeneratedModel:
        raise GeneratorNotReady("Генератор моделей не подключён")


def create_generator(spec: str) -> ModelGenerator:
    """stub | mock | "module:attr", где attr — класс либо готовый объект с process(prompt, ...)."""
    spec = spec.strip()
    if spec in ("", "stub"):
        return StubGenerator()
    if spec == "mock":
        return MockGenerator()
    module_name, _, attribute = spec.partition(":")
    try:
        generator = getattr(import_module(module_name), attribute)
    except (ImportError, AttributeError) as error:
        raise RuntimeError(f"Не удалось загрузить генератор {spec!r}: {error}") from error
    if isclass(generator):
        generator = generator()
    if not callable(getattr(generator, "process", None)):
        raise RuntimeError(f"Генератор {spec!r} должен иметь метод process(prompt, current_model)")
    return generator

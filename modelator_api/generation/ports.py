"""Граница между бэкендом и генератором моделей.

Согласованная командой сигнатура — process(prompt) -> {file, message}. Необязательный
второй аргумент current_model передаётся по предложению из ТЗ: правке нужна исходная
модель. Адаптер агента реализует ModelGenerator и ничего не знает про HTTP.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GeneratedModel:
    """Результат генерации: содержимое 3MF и сообщение для пользователя."""

    file: bytes
    message: str


class GeneratorError(Exception):
    """Генератор не смог выполнить запрос. Код уходит в JSON как есть.

    Коды из ТЗ: EMPTY_BUFFER, INCOMPATIBLE_LOOPS, EXPORT_FAILED, LIMIT_REACHED.
    """

    def __init__(self, message: str, code: str = "GENERATION_FAILED") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class GeneratorNotReady(NotImplementedError):
    """Генератор ещё не подключён."""


class ModelGenerator(Protocol):
    def process(self, prompt: str, current_model: bytes | None = None) -> GeneratedModel:
        """current_model равен None при создании новой модели."""
        ...

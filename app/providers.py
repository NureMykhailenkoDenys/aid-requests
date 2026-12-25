"""Провайдери тексту для поради. Провайдер отримує лише готовий запит і не має доступу до бази чи файлів."""
import json
from collections import deque
from pathlib import Path
from typing import Protocol


class TextProvider(Protocol):
    def generate(self, prompt: str) -> str:
        """Текст відповіді; TimeoutError – час вичерпано, інша OSError – сервіс недоступний."""


class MockLLM:
    """Тестовий двійник: повертає задані відповіді по черзі, виняток із черги піднімає одразу."""

    def __init__(self, *responses):
        self.responses = deque(responses)
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("Незапланований виклик провайдера")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response


ERRORS = {"timeout": TimeoutError, "unavailable": ConnectionError}


def mock_from_file(path):
    """Двійник для демонстрації. Рядок JSONL: {"raw": "..."} або {"error": "timeout" | "unavailable"}."""
    items = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return MockLLM(*(ERRORS[i["error"]]() if "error" in i else i["raw"] for i in items))

from pathlib import Path
from types import SimpleNamespace

import pytest

from quizgen.notes import load_notes

EXAMPLE = Path(__file__).parent.parent / "examples" / "how-the-internet-works.md"


@pytest.fixture
def notes() -> str:
    return load_notes(EXAMPLE)


class FakeClaude:
    """Stands in for anthropic.Anthropic: records the request and returns a canned tool call."""

    def __init__(self, payload=None, error: Exception | None = None, content=None):
        self.calls: list[dict] = []
        self._payload = payload
        self._error = error
        self._content = content
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        content = self._content if self._content is not None else [SimpleNamespace(type="tool_use", input=self._payload)]
        return SimpleNamespace(content=content)


@pytest.fixture
def fake_claude():
    return FakeClaude

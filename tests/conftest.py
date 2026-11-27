"""Pytest fixtures, built on `tests.support`, which plain imports also use."""

from __future__ import annotations

from typing import Any

import pytest

from tests.support import sample_trace_document


@pytest.fixture
def sample_trace() -> dict[str, Any]:
    """A fresh, well-formed trace document."""
    return sample_trace_document()

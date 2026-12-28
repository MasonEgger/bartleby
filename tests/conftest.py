# ABOUTME: Shared test fixtures for Bartleby test suite.
# Provides the sample-site path and pre-loaded config used by content tests.

import logging
from pathlib import Path

import pytest

from bartleby.config import BartlebyConfig, load_config


@pytest.fixture(autouse=True)
def _fresh_log_handlers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test with no CLI log handler.

    ``main`` attaches one to the ``sys.stderr`` of its first call and keeps it, and pytest
    closes that stream when the test that made the call ends.
    """
    monkeypatch.setattr(logging.getLogger("bartleby"), "handlers", [])


@pytest.fixture
def sample_site_path() -> Path:
    """Path to the on-disk sample site fixture used by content/build tests."""
    return Path(__file__).parent / "fixtures" / "site"


@pytest.fixture
def sample_config(sample_site_path: Path) -> BartlebyConfig:
    """Loaded :class:`BartlebyConfig` for the sample site fixture."""
    return load_config(sample_site_path / "bartleby.yml")

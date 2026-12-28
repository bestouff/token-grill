from pathlib import Path
from unittest.mock import AsyncMock

import pytest


@pytest.fixture(autouse=True)
def private_runtime_and_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Starting a runtime sweeps and tightens the private-copy folder, so no test may reach the real one."""
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "runtime-dir"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache-home"))


@pytest.fixture(autouse=True)
def mistral_keyring(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> AsyncMock:
    """Discovery in unit tests must not find a Vibe key from the user's real keyring."""
    lookup = AsyncMock(return_value=None)
    if request.node.get_closest_marker("integration") is None:
        monkeypatch.setattr("tokengrill.providers.mistral.auth.lookup_secret", lookup)
    return lookup

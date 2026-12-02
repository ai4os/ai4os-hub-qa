"""Tests for scripts/oscar_update.py."""

import importlib.util
import sys
import types
from pathlib import Path
from unittest import mock

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _load_oscar_update(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """Load scripts/oscar_update.py with a stubbed oscar_python package."""
    oscar_stub = types.ModuleType("oscar_python")
    client_stub = types.ModuleType("oscar_python.client_anon")
    client_stub.AnonymousClient = mock.MagicMock()
    oscar_stub.client_anon = client_stub
    monkeypatch.setitem(sys.modules, "oscar_python", oscar_stub)
    monkeypatch.setitem(sys.modules, "oscar_python.client_anon", client_stub)

    spec = importlib.util.spec_from_file_location(
        "oscar_update", SCRIPTS_DIR / "oscar_update.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_importing_module_has_no_side_effects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Loading the module must not construct an OSCAR client.

    The pre-refactor script ran client setup at import time; this guards
    against that regression.
    """
    module = _load_oscar_update(monkeypatch)
    client_cls = sys.modules["oscar_python.client_anon"].AnonymousClient
    client_cls.assert_not_called()
    assert callable(module.main)


def test_main_uses_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OSCAR_ENDPOINT", "https://oscar.example.org")
    monkeypatch.setenv("OSCAR_SERVICE_TOKEN", "s3cr3t")
    monkeypatch.setenv("OSCAR_SERVICE_NAME", "custom-service")
    monkeypatch.setenv("METADATA_PATH", "/tmp/metadata.json")
    monkeypatch.setenv("OSCAR_CLUSTER_ID", "cluster-1")

    module = _load_oscar_update(monkeypatch)
    client_cls = sys.modules["oscar_python.client_anon"].AnonymousClient
    client = client_cls.return_value

    module.main()

    client_cls.assert_called_once_with(
        {
            "cluster_id": "cluster-1",
            "endpoint": "https://oscar.example.org",
            "ssl": "true",
        }
    )
    client.run_service.assert_called_once_with(
        "custom-service", token="s3cr3t", input="/tmp/metadata.json"
    )


def test_main_exits_when_endpoint_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OSCAR_ENDPOINT", raising=False)
    monkeypatch.setenv("OSCAR_SERVICE_TOKEN", "s3cr3t")

    module = _load_oscar_update(monkeypatch)
    with pytest.raises(SystemExit) as excinfo:
        module.main()
    assert "OSCAR_ENDPOINT" in str(excinfo.value)

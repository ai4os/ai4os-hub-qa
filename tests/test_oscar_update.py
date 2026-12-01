"""Tests for scripts/oscar_update.py"""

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


class TestGetRequiredEnv:
    def test_returns_value_when_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("OSCAR_ENDPOINT", "https://oscar.example.org")
        module = _load_oscar_update(monkeypatch)
        assert module.get_required_env("OSCAR_ENDPOINT") == "https://oscar.example.org"

    def test_exits_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("OSCAR_SERVICE_TOKEN", raising=False)
        module = _load_oscar_update(monkeypatch)
        with pytest.raises(SystemExit) as excinfo:
            module.get_required_env("OSCAR_SERVICE_TOKEN")
        assert "OSCAR_SERVICE_TOKEN" in str(excinfo.value)


class TestMain:
    def test_main_uses_env_vars(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OSCAR_ENDPOINT", "https://oscar.example.org")
        monkeypatch.setenv("OSCAR_SERVICE_TOKEN", "s3cr3t")
        monkeypatch.setenv("OSCAR_SERVICE_NAME", "custom-service")
        monkeypatch.setenv("METADATA_PATH", "/tmp/metadata.json")
        monkeypatch.setenv("OSCAR_CLUSTER_ID", "cluster-1")

        module = _load_oscar_update(monkeypatch)
        client_cls = sys.modules["oscar_python.client_anon"].AnonymousClient
        client_cls.reset_mock()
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

    def test_main_defaults_for_optional_vars(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OSCAR_ENDPOINT", "https://oscar.example.org")
        monkeypatch.setenv("OSCAR_SERVICE_TOKEN", "s3cr3t")
        monkeypatch.delenv("OSCAR_SERVICE_NAME", raising=False)
        monkeypatch.delenv("METADATA_PATH", raising=False)
        monkeypatch.delenv("OSCAR_CLUSTER_ID", raising=False)

        module = _load_oscar_update(monkeypatch)
        client_cls = sys.modules["oscar_python.client_anon"].AnonymousClient
        client_cls.reset_mock()
        client = client_cls.return_value

        module.main()

        client.run_service.assert_called_once_with(
            "update-modules-service",
            token="s3cr3t",
            input="metadata.json",
        )

    def test_main_exits_when_endpoint_missing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("OSCAR_ENDPOINT", raising=False)
        monkeypatch.setenv("OSCAR_SERVICE_TOKEN", "s3cr3t")

        module = _load_oscar_update(monkeypatch)
        with pytest.raises(SystemExit) as excinfo:
            module.main()
        assert "OSCAR_ENDPOINT" in str(excinfo.value)

"""Every test gets its own empty data folder, so nothing touches your real data/."""
import importlib
import sys

import pytest


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    monkeypatch.setenv("OPSCOUT_DATA_DIR", str(tmp_path))
    for name in [m for m in sys.modules if m.startswith("opscout")]:
        del sys.modules[name]          # re-import so config picks up the new data dir
    importlib.import_module("opscout.config")
    yield tmp_path


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from opscout.web import app
    return TestClient(app, base_url="http://localhost:8765")


H = {"X-LG": "1"}

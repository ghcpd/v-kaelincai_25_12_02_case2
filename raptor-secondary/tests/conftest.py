import json
import os
import sys
import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.logger import configure_logging


@pytest.fixture(scope="session")
def test_data():
    path = os.path.join(os.path.dirname(__file__), "..", "data", "test_data.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(autouse=True)
def _configure_logging(tmp_path, monkeypatch):
    # Configure logging to a temp file for tests
    log_path = tmp_path / "log_post.txt"
    configure_logging(str(log_path))
    return log_path

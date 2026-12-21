import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    """كل اختبار يستخدم قاعدة بيانات مؤقتة مستقلة."""
    monkeypatch.setenv("MEME_DB", str(tmp_path / "test.db"))
    yield

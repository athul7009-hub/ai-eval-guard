from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ["ALLOW_DEV_SEED"] = "true"
os.environ["AUTH_REQUIRED"] = "true"


@pytest.fixture()
def test_client(tmp_path):
    db_file = tmp_path / "test_evalguard.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    from app.config import reset_settings_cache
    from app.database import init_db, reconfigure_engine

    os.environ["DATABASE_URL"] = db_url
    reset_settings_cache()
    reconfigure_engine(db_url)
    init_db()

    from fastapi.testclient import TestClient
    from app.main import create_app

    app = create_app()
    with TestClient(app) as client:
        yield client

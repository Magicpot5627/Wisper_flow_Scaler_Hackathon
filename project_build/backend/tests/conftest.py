import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
load_dotenv(BACKEND.parent / ".env")
_db_name = os.environ["TEST_DATABASE_URL"].rsplit("/", 1)[-1].split("?")[0]
assert _db_name.endswith("_test"), f"TEST_DATABASE_URL must point at a *_test database, not {_db_name!r}: the tests drop every table"
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["STUB_AI"] = "1"
os.environ["RATE_LIMIT"] = "1000/minute"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import models  # noqa: E402,F401
from db import Base, engine  # noqa: E402

Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)

import main  # noqa: E402


@pytest.fixture
def client():
    return TestClient(main.app)


@pytest.fixture
def make_guest():
    def make(language="en-IN"):
        c = TestClient(main.app)
        token = c.post("/api/guest", json={"language": language}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        c.token = token
        return c
    return make


@pytest.fixture
def guest(make_guest):
    return make_guest()

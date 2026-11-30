"""Settings from project_build/.env, the database engine, and the per-request session."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _require(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"Missing setting {name} in project_build/.env")
    return value


DATABASE_URL = _require("DATABASE_URL")
STUB_AI = os.environ.get("STUB_AI") == "1"
SARVAM_API_KEY = os.environ.get("SARVAM_API_KEY", "")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY", "")  # optional fallback
RATE_LIMIT = os.environ.get("RATE_LIMIT", "30/minute")
if not STUB_AI and not (SARVAM_API_KEY and os.environ.get("ANTHROPIC_API_KEY")):  # the anthropic SDK reads its key itself
    # The app must start without keys: fall back to demo mode (type instead of talk) rather than exit.
    print("SARVAM_API_KEY or ANTHROPIC_API_KEY not set: running in demo mode (STUB_AI=1).", file=sys.stderr)
    STUB_AI = True

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

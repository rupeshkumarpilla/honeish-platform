import os

os.environ["HONEISH_ENV"] = "test"
os.environ["HONEISH_DATABASE_URL"] = (
    "postgresql+psycopg://honeish:honeish-local-dev@127.0.0.1:5434/honeish_test"
)
os.environ["HONEISH_SECRET_KEY"] = "test-secret-key-0123456789-abcdefghijklmnop"
os.environ["HONEISH_CONNECTOR_KEY"] = "test-connector-key-0123456789-abcdefghijk"

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

os.environ["HONEISH_STORAGE_ROOT"] = tempfile.mkdtemp(prefix="honeish-test-storage-")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core import security  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.session import get_engine, get_sessionmaker  # noqa: E402

API_ROOT = Path(__file__).resolve().parents[1]
ADMIN_PW = "correct-horse-battery-staple"


@pytest.fixture(scope="session", autouse=True)
def migrated():
    get_settings.cache_clear()
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "migrations"))
    with get_engine().begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_db(migrated):
    with get_engine().begin() as c:
        tables = (
            c.execute(
                text(
                    "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename<>'alembic_version'"
                )
            )
            .scalars()
            .all()
        )
        c.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))
    from app.cli import seed

    seed()
    yield


@pytest.fixture
def db():
    with get_sessionmaker()() as s:
        yield s


@pytest.fixture
def client():
    from app.main import create_app

    with TestClient(create_app(), base_url="http://testserver") as c:
        yield c


def make_staff(db, email="admin@example.com", roles=None, break_glass=False, password=ADMIN_PW):
    from app.models import StaffUser

    u = StaffUser(
        email=email,
        full_name="Test " + email.split("@")[0],
        password_hash=security.hash_password(password),
        is_active=True,
        is_break_glass=break_glass,
        erp_roles=roles or [],
        erp_user=None if break_glass else email,
    )
    db.add(u)
    db.commit()
    return u


def login(client, email="admin@example.com", password=ADMIN_PW):
    r = client.post("/v1/admin/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    client.headers["x-csrf-token"] = r.json()["csrf_token"]
    return r.json()


@pytest.fixture
def admin(client, db):
    make_staff(db, break_glass=True)
    login(client)
    return client

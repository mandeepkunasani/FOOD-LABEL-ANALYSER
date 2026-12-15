import io
import os
import uuid

os.environ.update(
    ENV="test",
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://foodde:foodde@localhost:5432/foodde_test"),
    JWT_SECRET="test-secret-0123456789abcdef0123456789abcdef",
    AI_PROVIDER="fake",
    SCAN_DAILY_LIMIT="50",
)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402

BACKEND = os.path.dirname(os.path.dirname(__file__))


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Build the test schema through the real Alembic migrations."""
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    cfg = Config(os.path.join(BACKEND, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND, "alembic"))
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.begin() as c:
        c.execute(text("TRUNCATE users, refresh_tokens, scans, scan_images, chat_messages, health_profiles CASCADE"))


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client: TestClient, email: str | None = None, password: str = "Passw0rd1") -> dict:
    email = email or f"user-{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": password, "full_name": "Test User"})
    assert r.status_code == 201, r.text
    data = r.json()
    return {"email": email, "password": password, "token": data["access_token"], "id": data["user"]["id"],
            "headers": {"Authorization": f"Bearer {data['access_token']}"}, "cookie": r.cookies.get("foodde_refresh")}


@pytest.fixture
def user(client):
    return register(client)


@pytest.fixture
def other(client):
    return register(client)


BISCUITS = (
    "Ingredients: Refined wheat flour (maida), sugar, palm oil, milk solids, salt, flavour enhancer (INS 621), "
    "emulsifier (soy lecithin). Contains wheat, milk, soy. May contain traces of nuts. "
    "Nutrition per 100g: energy 480 kcal, fat 20 g, saturated fat 9 g, sugars 25 g, salt 0.9 g, protein 7 g"
)


def png_bytes(w: int = 800, h: int = 600) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (240, 230, 210)).save(buf, "PNG")
    return buf.getvalue()


def scan_text(client, u, text=BISCUITS, name="Cream biscuits"):
    r = client.post("/api/scans", headers=u["headers"], data={"text": text, "product_name": name})
    assert r.status_code == 201, r.text
    return r.json()

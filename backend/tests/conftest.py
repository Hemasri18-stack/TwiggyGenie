import os

os.environ["APP_ENV"] = "development"
os.environ["DEV_AUTH_ENABLED"] = "true"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["TOKEN_SIGNING_SECRET"] = "test-only-secret-which-is-at-least-32-bytes-long"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import create_app
from app.models import Dish, Restaurant


def bearer_headers(client, city="Bengaluru"):
    response = client.post("/api/eval/token", json={
        "diet": "veg", "allergens": [], "city": city, "budget": 500,
    })
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory.begin() as session:
        session.add(Restaurant(id="R1", name="Cafe", city="Pune", cuisine="South Indian", description="Fresh food",
                               lat=18.52, lng=73.85, rating=4.4, open_hours="10-22", is_open=True, price_band=2))
        session.add(Restaurant(id="R2", name="Closed", city="Pune", cuisine="North Indian", description="Closed",
                               lat=18.52, lng=73.85, rating=4, open_hours="10-22", is_open=False, price_band=2))
        session.add(Dish(id="D1", restaurant_id="R1", name="Dosa", veg_type="veg", jain_friendly=True,
                         spice_level=0, allergens=None, price=Decimal("100"), prep_minutes=10, rating=4.2))
        session.add(Dish(id="D2", restaurant_id="R1", name="Egg Rice", veg_type="egg", jain_friendly=False,
                         spice_level=2, allergens=["egg", "soy"], price=Decimal("120.50"), prep_minutes=15, rating=4))
        session.add(Dish(id="D3", restaurant_id="R2", name="Closed Thali", veg_type="veg", jain_friendly=False,
                         spice_level=2, allergens=["dairy"], price=Decimal("200"), prep_minutes=20, rating=4))
    yield factory
    engine.dispose()


from decimal import Decimal


@pytest.fixture
def client(session_factory):
    def override_db():
        with session_factory() as session:
            yield session
    app = create_app()
    app.dependency_overrides[get_db] = override_db
    from app.database.session import SessionLocal
    previous = SessionLocal.kw.get("bind")
    SessionLocal.configure(bind=session_factory.kw["bind"])
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    if previous is not None:
        SessionLocal.configure(bind=previous)

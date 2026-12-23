import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Dish, Restaurant


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    app.state.testing_session_factory = TestingSession
    Base.metadata.create_all(engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestingSession.begin() as db:
        db.add(Restaurant(id="R001", name="Sample Kitchen", city="Bengaluru", cuisine="Indian", description="Sample", lat=12.97, lng=77.59, rating=4.5, open_hours="all day", is_open=True, price_band=2))
        db.add(Restaurant(id="R002", name="Closed Kitchen", city="Bengaluru", cuisine="Indian", description="Closed", lat=12.98, lng=77.60, rating=4.0, open_hours="", is_open=False, price_band=3))
        db.add(Restaurant(id="R003", name="Other Kitchen", city="Bengaluru", cuisine="Indian", description="Other", lat=12.99, lng=77.61, rating=4.0, open_hours="all day", is_open=True, price_band=3))
        db.add_all([
            Dish(id="D0001", restaurant_id="R001", name="Rice Bowl", veg_type="veg", jain_friendly=True, spice_level=1, allergens=["peanut"], allergens_known=True, price="100.00", prep_minutes=10, rating=4.4),
            Dish(id="D0002", restaurant_id="R001", name="Egg Curry", veg_type="egg", jain_friendly=False, spice_level=3, allergens=[], allergens_known=True, price="150.00", prep_minutes=15, rating=4.2),
            Dish(id="D0003", restaurant_id="R001", name="Chicken Curry", veg_type="nonveg", jain_friendly=False, spice_level=5, allergens=[], allergens_known=True, price="200.00", prep_minutes=20, rating=4.1),
            Dish(id="D0004", restaurant_id="R002", name="Closed Rice", veg_type="veg", jain_friendly=True, spice_level=1, allergens=[], allergens_known=True, price="100.00", prep_minutes=10, rating=4.0),
            Dish(id="D0005", restaurant_id="R003", name="Other Rice", veg_type="veg", jain_friendly=True, spice_level=1, allergens=[], allergens_known=True, price="100.00", prep_minutes=10, rating=4.0),
        ])
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def auth_headers(client):
    response = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}

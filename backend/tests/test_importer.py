import json
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import Dish, Restaurant
from scripts import seed_database


def test_dataset_import_is_complete_and_idempotent(tmp_path: Path, monkeypatch):
    database = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(seed_database, "engine", database)
    monkeypatch.setattr(seed_database, "SessionLocal", sessionmaker(bind=database, autoflush=False, expire_on_commit=False))
    source = Path(__file__).resolve().parents[2] / "twiggy_genie_v1"
    first = seed_database.import_dataset(source)
    second = seed_database.import_dataset(source)
    assert first["restaurants_imported"] == 120
    assert first["dishes_imported"] == 3000
    assert first["rejected"] == []
    assert second["rejected"] == []
    with sessionmaker(bind=database)() as session:
        assert session.scalar(select(func.count()).select_from(Restaurant)) == 120
        assert session.scalar(select(func.count()).select_from(Dish)) == 3000


def test_importer_reports_invalid_and_orphan_records(tmp_path: Path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    (source / "restaurants.json").write_text(json.dumps([{
        "id": "R1", "name": "Cafe", "city": "Pune", "cuisine": "South Indian", "description": "x",
        "lat": 18.5, "lng": 73.8, "rating": 4.2, "open_hours": "10-22", "is_open": True, "price_band": 2
    }]), encoding="utf-8")
    (source / "dishes.json").write_text(json.dumps([{
        "id": "D1", "restaurant_id": "NOPE", "name": "Food", "veg_type": "veg", "jain_friendly": False,
        "spice_level": 1, "allergens": [], "price": 100, "prep_minutes": 10, "rating": 4
    }]), encoding="utf-8")
    database = create_engine(f"sqlite:///{tmp_path / 'invalid.db'}")
    monkeypatch.setattr(seed_database, "engine", database)
    monkeypatch.setattr(seed_database, "SessionLocal", sessionmaker(bind=database))
    result = seed_database.import_dataset(source)
    assert result["restaurants_imported"] == 1
    assert result["dishes_imported"] == 0
    assert "unknown restaurant_id" in result["rejected"][0]["reason"]

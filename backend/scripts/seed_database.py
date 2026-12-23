"""Validate and idempotently import the provided JSON dataset."""
import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.models import Dish, Restaurant  # noqa: E402


class RestaurantRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    city: str = Field(min_length=1)
    cuisine: str = Field(min_length=1)
    description: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    rating: float = Field(ge=0, le=5)
    open_hours: str
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    restaurant_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    veg_type: str
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str] | None
    price: Decimal = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: float = Field(ge=0, le=5)

    @model_validator(mode="after")
    def valid_diet_type(self):
        if self.veg_type not in {"veg", "egg", "nonveg"}:
            raise ValueError("veg_type must be veg, egg, or nonveg")
        return self


def load_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, list):
        raise ValueError(f"Expected a JSON array in {path}")
    return value


def import_dataset(dataset_dir: Path) -> dict:
    raw_restaurants = load_json(dataset_dir / "restaurants.json")
    raw_dishes = load_json(dataset_dir / "dishes.json")
    rejected: list[dict] = []
    restaurants: dict[str, RestaurantRecord] = {}
    dishes: dict[str, DishRecord] = {}
    for index, raw in enumerate(raw_restaurants):
        try:
            record = RestaurantRecord.model_validate(raw)
            if record.id in restaurants:
                raise ValueError("duplicate restaurant id")
            restaurants[record.id] = record
        except (ValidationError, ValueError) as exc:
            rejected.append({"file": "restaurants.json", "index": index, "reason": str(exc)})
    for index, raw in enumerate(raw_dishes):
        try:
            record = DishRecord.model_validate(raw)
            if record.id in dishes:
                raise ValueError("duplicate dish id")
            if record.restaurant_id not in restaurants:
                raise ValueError(f"unknown restaurant_id: {record.restaurant_id}")
            dishes[record.id] = record
        except (ValidationError, ValueError) as exc:
            rejected.append({"file": "dishes.json", "index": index, "reason": str(exc)})

    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as session:
        for record in restaurants.values():
            row = session.get(Restaurant, record.id)
            values = record.model_dump()
            if row is None:
                session.add(Restaurant(**values))
            else:
                for key, value in values.items():
                    if key != "id":
                        setattr(row, key, value)
        for record in dishes.values():
            row = session.get(Dish, record.id)
            values = record.model_dump()
            values["allergens"] = values["allergens"] or None
            if row is None:
                session.add(Dish(**values))
            else:
                for key, value in values.items():
                    if key != "id":
                        setattr(row, key, value)
    return {"restaurants_seen": len(raw_restaurants), "restaurants_imported": len(restaurants),
            "dishes_seen": len(raw_dishes), "dishes_imported": len(dishes), "rejected": rejected}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=ROOT / "twiggy_genie_v1")
    parser.add_argument("--report", type=Path, default=ROOT / "data" / "import_report.json")
    args = parser.parse_args()
    summary = import_dataset(args.dataset)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rejected"}, indent=2))
    print(f"Rejected records: {len(summary['rejected'])}; report: {args.report}")
    sys.exit(1 if summary["rejected"] else 0)

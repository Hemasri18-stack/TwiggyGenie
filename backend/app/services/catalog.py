from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.models.catalog import Dish, Restaurant


def search_restaurants(session: Session, *, q: str | None = None, city: str | None = None,
                       cuisine: str | None = None, is_open: bool | None = None,
                       max_price_band: int | None = None, max_budget: int | None = None,
                       sort_by: str = "id", descending: bool = False,
                       limit: int = 20, offset: int = 0):
    statement = select(Restaurant)
    if q:
        term = f"%{q.strip()}%"
        statement = statement.where(or_(Restaurant.name.ilike(term), Restaurant.cuisine.ilike(term), Restaurant.description.ilike(term)))
    if city:
        statement = statement.where(Restaurant.city.ilike(city.strip()))
    if cuisine:
        statement = statement.where(Restaurant.cuisine.ilike(cuisine.strip()))
    if is_open is not None:
        statement = statement.where(Restaurant.is_open.is_(is_open))
    if max_price_band is not None:
        statement = statement.where(Restaurant.price_band <= max_price_band)
    if max_budget is not None:
        statement = statement.where(exists(select(Dish.id).where(Dish.restaurant_id == Restaurant.id,
                                                                  Dish.price <= max_budget)))
    sort_column = {"id": Restaurant.id, "name": Restaurant.name, "rating": Restaurant.rating,
                   "price_band": Restaurant.price_band}[sort_by]
    rows = session.scalars(statement.order_by(sort_column.desc() if descending else sort_column.asc(), Restaurant.id)
                           .offset(offset).limit(limit)).all()
    count = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    return rows, count


def search_dishes(session: Session, *, q: str | None = None, restaurant_id: str | None = None,
                  max_price: int | None = None, veg_type: str | None = None,
                  jain_friendly: bool | None = None, allergen_free: str | None = None,
                  available: bool | None = None, cuisine: str | None = None,
                  limit: int = 50, offset: int = 0):
    statement = select(Dish)
    if q:
        statement = statement.where(Dish.name.ilike(f"%{q.strip()}%"))
    if restaurant_id:
        statement = statement.where(Dish.restaurant_id == restaurant_id)
    if cuisine:
        statement = statement.join(Restaurant, Restaurant.id == Dish.restaurant_id).where(Restaurant.cuisine.ilike(cuisine.strip()))
    if available is not None:
        if not cuisine:
            statement = statement.join(Restaurant, Restaurant.id == Dish.restaurant_id)
        statement = statement.where(Restaurant.is_open.is_(available))
    if max_price is not None:
        statement = statement.where(Dish.price <= max_price)
    if veg_type:
        statement = statement.where(Dish.veg_type == veg_type)
    if jain_friendly is not None:
        statement = statement.where(Dish.jain_friendly.is_(jain_friendly))
    if allergen_free:
        # SQLite and PostgreSQL JSON containment differ. Filter the small catalog in Python
        # and explicitly exclude null/unknown metadata from an allergen-free claim.
        all_rows = session.scalars(statement.order_by(Dish.id)).all()
        safe_rows = [row for row in all_rows if row.allergens is not None
                     and allergen_free.casefold() not in {label.casefold() for label in row.allergens}]
        count = len(safe_rows)
        rows = safe_rows[offset:offset + limit]
        return rows, count
    count = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.scalars(statement.order_by(Dish.id).offset(offset).limit(limit)).all()
    return rows, count

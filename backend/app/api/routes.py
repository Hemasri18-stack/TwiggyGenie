from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import current_user_claims, current_user_id
from app.core.config import get_settings
from app.database.session import get_db
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Order
from app.schemas import AddCartItem, DeliveryLocation, EvalTokenRequest, EvalTokenResponse, OrderCreate, QuantityUpdate
from app.services.identity import issue_token
from app.services import catalog, commerce

router = APIRouter(prefix="/api/v1")
eval_router = APIRouter()


@eval_router.post("/api/eval/token", response_model=EvalTokenResponse)
def eval_token(body: EvalTokenRequest):
    token, _ = issue_token(body.model_dump())
    return {"token": token}


@router.get("/restaurants")
def restaurants(q: str | None = Query(None, max_length=120), city: str | None = Query(None, max_length=100),
                cuisine: str | None = Query(None, max_length=100), is_open: bool | None = None,
                max_price_band: int | None = Query(None, ge=1, le=4), budget: int | None = Query(None, ge=0),
                limit: int = Query(20, ge=1, le=100),
                sort_by: str = Query("id", pattern="^(id|name|rating|price_band)$"), descending: bool = False,
                offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    rows, total = catalog.search_restaurants(db, q=q, city=city, cuisine=cuisine, is_open=is_open,
                                               max_price_band=max_price_band, max_budget=budget,
                                               sort_by=sort_by, descending=descending,
                                               limit=limit, offset=offset)
    return {"items": rows, "total": total, "limit": limit, "offset": offset}


@router.get("/restaurants/{restaurant_id}")
def restaurant_detail(restaurant_id: str, db: Session = Depends(get_db)):
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(404, "Restaurant not found.")
    return restaurant


@router.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, db: Session = Depends(get_db)):
    if db.get(Restaurant, restaurant_id) is None:
        raise HTTPException(404, "Restaurant not found.")
    return db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()


@router.get("/dishes")
def dishes(q: str | None = Query(None, max_length=120), restaurant_id: str | None = None,
           max_price: int | None = Query(None, ge=0), veg_type: str | None = Query(None, pattern="^(veg|egg|nonveg)$"),
           jain_friendly: bool | None = None, allergen_free: str | None = Query(None, max_length=50),
           available: bool | None = None, cuisine: str | None = Query(None, max_length=100),
           limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    rows, total = catalog.search_dishes(db, q=q, restaurant_id=restaurant_id, max_price=max_price,
                                         veg_type=veg_type, jain_friendly=jain_friendly,
                                         allergen_free=allergen_free, available=available, cuisine=cuisine,
                                         limit=limit, offset=offset)
    return {"items": rows, "total": total, "limit": limit, "offset": offset}


@router.get("/dishes/{dish_id}")
def dish_detail(dish_id: str, db: Session = Depends(get_db)):
    dish = db.get(Dish, dish_id)
    if not dish:
        raise HTTPException(404, "Dish not found.")
    return dish


@router.get("/cart")
def view_cart(user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    return commerce.cart_view(commerce.get_cart(db, user_id))


@router.post("/cart/items", status_code=200)
def add_cart_item(body: AddCartItem, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    try:
        result = commerce.add_item(db, user_id, body.dish_id, body.quantity)
        db.commit()
        return commerce.cart_view(result)
    except commerce.CommerceError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.detail)


@router.patch("/cart/items/{dish_id}")
def update_cart_item(dish_id: str, body: QuantityUpdate, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    try:
        result = commerce.update_item(db, user_id, dish_id, body.quantity)
        db.commit()
        return commerce.cart_view(result)
    except commerce.CommerceError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.detail)


@router.delete("/cart/items/{dish_id}")
def delete_cart_item(dish_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    result = commerce.remove_item(db, user_id, dish_id)
    db.commit()
    return commerce.cart_view(result)


@router.delete("/cart")
def clear_cart(user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    cart = commerce.get_cart(db, user_id)
    cart.items.clear()
    cart.restaurant_id = None
    db.commit()
    return commerce.cart_view(commerce.get_cart(db, user_id))


@router.post("/orders/preview")
def order_preview(body: DeliveryLocation | None = None, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        data, confirmation_id = commerce.create_confirmation(db, user_id, body.model_dump() if body else None,
                                settings.travel_speed_kmh, settings.travel_buffer_minutes,
                                settings.order_confirmation_ttl_seconds)
        db.commit()
        data["confirmation_id"] = confirmation_id
        return data
    except commerce.CommerceError as exc:
        raise HTTPException(exc.status_code, exc.detail)


@router.post("/orders", status_code=201)
def place_order(body: OrderCreate, user_id: str = Depends(current_user_id),
                claims: dict = Depends(current_user_claims),
                db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        delivery = body.delivery.model_dump() if body.delivery else None
        confirmed_snapshot = commerce.consume_confirmation(db, user_id, body.confirmation_id, delivery,
                                     settings.travel_speed_kmh, settings.travel_buffer_minutes)
        order = commerce.place_order(db, user_id, delivery,
                                     settings.travel_speed_kmh, settings.travel_buffer_minutes,
                                     commerce.ProfileOrderAuthorizationService(claims.get("profile")),
                                     body.idempotency_key, confirmed_snapshot=confirmed_snapshot)
        db.commit()
        return commerce.order_view(order)
    except commerce.CommerceError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.detail)


@router.get("/orders")
def list_orders(user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    rows = db.scalars(select(Order).where(Order.user_id == user_id).options(selectinload(Order.items),
                                                                            selectinload(Order.history))
                      .order_by(Order.created_at.desc())).all()
    return [commerce.order_view(order) for order in rows]


@router.get("/orders/{order_id}")
def track_order(order_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user_id)
                      .options(selectinload(Order.items), selectinload(Order.history)))
    if order is None:
        raise HTTPException(404, "Order not found.")
    return commerce.order_view(order)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, user_id: str = Depends(current_user_id), db: Session = Depends(get_db)):
    try:
        order = commerce.transition_order(db, user_id, order_id, "CANCELLED")
        db.commit()
        return commerce.order_view(order)
    except commerce.CommerceError as exc:
        db.rollback()
        raise HTTPException(exc.status_code, exc.detail)


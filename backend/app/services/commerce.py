from decimal import Decimal
import hashlib
import json
from datetime import datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt, ceil
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem, Order, OrderConfirmation, OrderItem, OrderStatusHistory

ZERO = Decimal("0.00")
TRANSITIONS = {"PLACED": {"ACCEPTED", "CANCELLED"}, "ACCEPTED": {"PREPARING", "CANCELLED"},
               "PREPARING": {"OUT_FOR_DELIVERY"}, "OUT_FOR_DELIVERY": {"DELIVERED"},
               "DELIVERED": set(), "CANCELLED": set()}

# No-op in production; tests replace this with a barrier to align independent workers.
_before_confirmation_consume_update = lambda: None


class CommerceError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail, self.status_code = detail, status_code


def get_cart(session: Session, user_id: str) -> Cart:
    cart = session.scalar(select(Cart).where(Cart.user_id == user_id).options(selectinload(Cart.items).selectinload(CartItem.dish)))
    if cart is None:
        cart = Cart(user_id=user_id)
        session.add(cart)
        session.flush()
    return cart


def cart_view(cart: Cart) -> dict:
    lines = [{"dish_id": item.dish_id, "name": item.dish.name, "quantity": item.quantity,
              "unit_price": f"{Decimal(item.dish.price):.2f}",
              "subtotal": f"{Decimal(item.dish.price) * item.quantity:.2f}"}
             for item in cart.items]
    subtotal = sum((Decimal(line["subtotal"]) for line in lines), ZERO)
    return {"restaurant_id": cart.restaurant_id, "items": lines, "subtotal": f"{subtotal:.2f}",
            "fees": "0.00", "total": f"{subtotal:.2f}"}


def order_view(order: Order) -> dict:
    return {"id": order.id, "status": order.status, "restaurant_id": order.restaurant_id,
            "items": [{"dish_id": item.dish_id, "name": item.dish_name, "quantity": item.quantity,
                       "unit_price": f"{Decimal(item.unit_price):.2f}", "subtotal": f"{Decimal(item.line_total):.2f}"}
                      for item in order.items],
            "subtotal": f"{Decimal(order.subtotal):.2f}", "fees": f"{Decimal(order.fees):.2f}",
            "total": f"{Decimal(order.total):.2f}", "prep_minutes": order.prep_minutes,
            "travel_minutes": order.travel_minutes, "eta_minutes": order.eta_minutes,
            "created_at": order.created_at, "history": [{"status": event.status, "created_at": event.created_at}
                                                          for event in order.history]}


def add_item(session: Session, user_id: str, dish_id: str, quantity: int) -> Cart:
    if quantity < 1 or quantity > 99:
        raise CommerceError("Quantity must be between 1 and 99.", 422)
    dish = session.get(Dish, dish_id)
    if dish is None:
        raise CommerceError("Dish not found.", 404)
    restaurant = session.get(Restaurant, dish.restaurant_id)
    if restaurant is None:
        raise CommerceError("Dish restaurant not found.", 409)
    if not restaurant.is_open:
        raise CommerceError("Restaurant is closed and cannot accept orders.", 409)
    cart = get_cart(session, user_id)
    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise CommerceError("A cart can contain items from one restaurant. Clear the cart first.", 409)
    cart.restaurant_id = dish.restaurant_id
    item = session.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id))
    if item:
        if item.quantity + quantity > 99:
            raise CommerceError("Combined item quantity cannot exceed 99.", 422)
        item.quantity += quantity
    else:
        session.add(CartItem(cart_id=cart.id, dish_id=dish_id, quantity=quantity))
    session.flush()
    # get_cart may have loaded the empty relationship before the new CartItem
    # was flushed. Expire it so cart_view reads the committed-to-this-session
    # collection instead of serializing that stale identity-map value.
    session.expire(cart, ["items"])
    return get_cart(session, user_id)


def update_item(session: Session, user_id: str, dish_id: str, quantity: int) -> Cart:
    cart = get_cart(session, user_id)
    item = session.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id))
    if item is None:
        raise CommerceError("Cart item not found.", 404)
    if quantity < 1 or quantity > 99:
        raise CommerceError("Quantity must be between 1 and 99.", 422)
    item.quantity = quantity
    session.flush()
    return get_cart(session, user_id)


def remove_item(session: Session, user_id: str, dish_id: str) -> Cart:
    cart = get_cart(session, user_id)
    item = session.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id))
    if item:
        cart.items.remove(item)
        session.delete(item)
        session.flush()
    if not cart.items:
        cart.restaurant_id = None
    return get_cart(session, user_id)


def preview(session: Session, user_id: str, delivery: dict | None, speed_kmh: float, buffer: int) -> dict:
    cart = get_cart(session, user_id)
    if not cart.items:
        raise CommerceError("Cart is empty.", 409)
    restaurant = session.get(Restaurant, cart.restaurant_id)
    if not restaurant or not restaurant.is_open:
        raise CommerceError("Restaurant is unavailable.", 409)
    view = cart_view(cart)
    prep = max(item.dish.prep_minutes for item in cart.items)
    travel = 0
    if delivery:
        distance = haversine_km(restaurant.lat, restaurant.lng, delivery["lat"], delivery["lng"])
        travel = ceil(distance / speed_kmh * 60) + buffer
    view.update({"restaurant": restaurant, "prep_minutes": prep, "travel_minutes": travel, "eta_minutes": prep + travel})
    return view


def cart_snapshot(session: Session, user_id: str, delivery: dict | None, speed_kmh: float, buffer: int) -> tuple[dict, str]:
    data = preview(session, user_id, delivery, speed_kmh, buffer)
    return data, snapshot_digest(data, delivery)


def snapshot_digest(data: dict, delivery: dict | None) -> str:
    normalized = {"restaurant_id": data["restaurant_id"], "items": sorted(data["items"], key=lambda x: x["dish_id"]),
                  "subtotal": data["subtotal"], "fees": data["fees"], "total": data["total"],
                  "prep_minutes": data["prep_minutes"], "travel_minutes": data["travel_minutes"],
                  "eta_minutes": data["eta_minutes"], "delivery": delivery}
    return hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def create_confirmation(session: Session, user_id: str, delivery: dict | None, speed_kmh: float, buffer: int,
                        ttl_seconds: int) -> tuple[dict, str]:
    from secrets import token_urlsafe
    data, digest = cart_snapshot(session, user_id, delivery, speed_kmh, buffer)
    confirmation_id = token_urlsafe(32)
    session.add(OrderConfirmation(id=confirmation_id, user_id=user_id, snapshot_hash=digest,
                                  delivery_json=json.dumps(delivery, sort_keys=True),
                                  expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)))
    session.flush()
    return data, confirmation_id


def consume_confirmation(session: Session, user_id: str, confirmation_id: str, delivery: dict | None,
                         speed_kmh: float, buffer: int) -> dict:
    confirmation = session.get(OrderConfirmation, confirmation_id)
    if confirmation is None or confirmation.user_id != user_id or confirmation.used:
        raise CommerceError("Order confirmation is invalid.", 409)
    expires = confirmation.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        raise CommerceError("Order confirmation has expired.", 409)
    data, digest = cart_snapshot(session, user_id, delivery, speed_kmh, buffer)
    if digest != confirmation.snapshot_hash or json.dumps(delivery, sort_keys=True) != confirmation.delivery_json:
        raise CommerceError("Cart or delivery details changed after confirmation.", 409)
    # The conditional UPDATE is the single-use gate. Concurrent transactions may
    # both validate the snapshot, but only one can change used=False to True.
    _before_confirmation_consume_update()
    try:
        result = session.execute(
            update(OrderConfirmation)
            .where(OrderConfirmation.id == confirmation_id,
                   OrderConfirmation.user_id == user_id,
                   OrderConfirmation.used.is_(False),
                   OrderConfirmation.expires_at > datetime.now(timezone.utc),
                   OrderConfirmation.snapshot_hash == digest,
                   OrderConfirmation.delivery_json == json.dumps(delivery, sort_keys=True))
            .values(used=True)
            # SQLite returns naive DateTime values; keep this conditional predicate SQL-side.
            .execution_options(synchronize_session=False)
        )
    except OperationalError as exc:
        # SQLite WAL can reject a reader-to-writer upgrade with SQLITE_BUSY_SNAPSHOT.
        # Convert only a confirmed lost race into replay rejection; unrelated DB errors
        # (and lock errors without a committed winner) remain visible to the caller.
        session.rollback()
        if "locked" not in str(exc).lower() and "busy" not in str(exc).lower():
            raise
        already_used = session.scalar(
            select(OrderConfirmation.used).where(OrderConfirmation.id == confirmation_id,
                                                  OrderConfirmation.user_id == user_id)
        )
        if already_used is True:
            raise CommerceError("Order confirmation is invalid, expired, or already used.", 409) from exc
        raise
    if result.rowcount != 1:
        raise CommerceError("Order confirmation is invalid, expired, or already used.", 409)
    session.flush()
    return data


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dlat, dlon = radians(lat2-lat1), radians(lon2-lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1))*cos(radians(lat2))*sin(dlon/2)**2
    return 6371.0 * 2 * asin(sqrt(a))


class OrderAuthorizationService:
    """Part 4 hook. Production must replace with policy and confirmation checks."""
    def authorize(self, user_id: str, preview_data: dict, authorization_context: dict | None = None) -> None:
        raise CommerceError("Order authorization integration is not configured.", 503)


class ProfileOrderAuthorizationService(OrderAuthorizationService):
    """Deterministic, fail-closed checks using only verified token profile and dish fields."""
    allowed_types = {"veg": {"veg"}, "jain": {"veg"},
                     "eggetarian": {"veg", "egg"}, "nonveg": {"veg", "egg", "nonveg"}}

    def __init__(self, profile: dict | None):
        self.profile = profile

    def authorize(self, user_id: str, preview_data: dict, authorization_context: dict | None = None) -> None:
        profile = self.profile
        if not isinstance(profile, dict):
            raise CommerceError("Verified dietary profile is unavailable.", 403)
        diet, budget, allergens = profile.get("diet"), profile.get("budget"), profile.get("allergens")
        if not isinstance(diet, str) or diet not in self.allowed_types or not isinstance(budget, int) or isinstance(budget, bool) or budget < 0:
            raise CommerceError("Dietary profile is invalid or incomplete.", 403)
        if not isinstance(allergens, list) or not all(isinstance(item, str) and item.strip() for item in allergens):
            raise CommerceError("Allergen profile is invalid or incomplete.", 403)
        if Decimal(preview_data["total"]) > Decimal(budget):
            raise CommerceError("Order total exceeds the profile budget.", 403)
        dishes = (authorization_context or {}).get("dishes")
        if not isinstance(dishes, list) or len(dishes) != len(preview_data.get("items", [])):
            raise CommerceError("Dish safety data is unavailable.", 403)
        avoided = {item.strip().casefold() for item in allergens}
        for dish in dishes:
            veg_type = dish.veg_type
            if not isinstance(veg_type, str) or veg_type not in {"veg", "egg", "nonveg"}:
                raise CommerceError("Dish dietary information is unavailable.", 403)
            if veg_type not in self.allowed_types[diet]:
                raise CommerceError("Cart contains a dish incompatible with the dietary profile.", 403)
            if diet == "jain" and (veg_type != "veg" or dish.jain_friendly is not True):
                raise CommerceError("Cart contains a dish incompatible with the Jain profile.", 403)
            if dish.allergens is None or not isinstance(dish.allergens, list) or not all(
                    isinstance(item, str) and item.strip() for item in dish.allergens):
                raise CommerceError("Dish allergen information is unavailable.", 403)
            present = {item.strip().casefold() for item in dish.allergens}
            if present & avoided:
                raise CommerceError("Cart contains an allergen listed in the profile.", 403)


def place_order(session: Session, user_id: str, delivery: dict | None, speed_kmh: float, buffer: int,
                authorization: OrderAuthorizationService, idempotency_key: str | None = None,
                authorization_context: dict | None = None, confirmed_snapshot: dict | None = None) -> Order:
    if idempotency_key:
        existing = session.scalar(select(Order).where(Order.user_id == user_id, Order.idempotency_key == idempotency_key))
        if existing:
            return existing
    # On PostgreSQL/MySQL, lock the cart row through snapshot validation and order creation.
    if session.bind is not None and session.bind.dialect.name != "sqlite":
        session.scalar(select(Cart.id).where(Cart.user_id == user_id).with_for_update())
    data, current_digest = cart_snapshot(session, user_id, delivery, speed_kmh, buffer)
    if confirmed_snapshot is None or snapshot_digest(confirmed_snapshot, delivery) != current_digest:
        raise CommerceError("Order confirmation snapshot is missing or no longer matches the cart.", 409)
    cart = get_cart(session, user_id)
    dishes = [session.get(Dish, line["dish_id"]) for line in data["items"]]
    if any(dish is None for dish in dishes):
        raise CommerceError("Dish safety data is unavailable.", 403)
    context = {**(authorization_context or {}), "dishes": dishes}
    # Final policy check occurs after snapshot validation and immediately before order creation.
    authorization.authorize(user_id, data, context)
    order = Order(id=str(uuid4()), user_id=user_id, restaurant_id=cart.restaurant_id, status="PLACED",
                  idempotency_key=idempotency_key, subtotal=Decimal(data["subtotal"]), fees=ZERO,
                  total=Decimal(data["total"]), eta_minutes=data["eta_minutes"],
                  prep_minutes=data["prep_minutes"], travel_minutes=data["travel_minutes"],
                  delivery_lat=delivery["lat"] if delivery else None, delivery_lng=delivery["lng"] if delivery else None)
    for line in data["items"]:
        order.items.append(OrderItem(dish_id=line["dish_id"], dish_name=line["name"], quantity=line["quantity"],
                                     unit_price=Decimal(line["unit_price"]), line_total=Decimal(line["subtotal"])))
    order.history.append(OrderStatusHistory(status="PLACED"))
    session.add(order)
    cart.items.clear()
    cart.restaurant_id = None
    session.flush()
    return order


def transition_order(session: Session, user_id: str, order_id: str, new_status: str) -> Order:
    order = session.scalar(select(Order).where(Order.id == order_id, Order.user_id == user_id))
    if order is None:
        raise CommerceError("Order not found.", 404)
    if new_status not in TRANSITIONS.get(order.status, set()):
        raise CommerceError(f"Cannot transition order from {order.status} to {new_status}.", 409)
    order.status = new_status
    order.history.append(OrderStatusHistory(status=new_status))
    session.flush()
    return order

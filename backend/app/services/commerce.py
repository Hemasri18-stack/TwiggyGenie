from decimal import Decimal
from math import asin, cos, radians, sin, sqrt, ceil
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem, Order, OrderItem, OrderStatusHistory

ZERO = Decimal("0.00")
TRANSITIONS = {"PLACED": {"ACCEPTED", "CANCELLED"}, "ACCEPTED": {"PREPARING", "CANCELLED"},
               "PREPARING": {"OUT_FOR_DELIVERY"}, "OUT_FOR_DELIVERY": {"DELIVERED"},
               "DELIVERED": set(), "CANCELLED": set()}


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


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dlat, dlon = radians(lat2-lat1), radians(lon2-lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1))*cos(radians(lat2))*sin(dlon/2)**2
    return 6371.0 * 2 * asin(sqrt(a))


class OrderAuthorizationService:
    """Part 4 hook. Production must replace with policy and confirmation checks."""
    def authorize(self, user_id: str, preview_data: dict, authorization_context: dict | None = None) -> None:
        raise CommerceError("Order authorization integration is not configured.", 503)


def place_order(session: Session, user_id: str, delivery: dict | None, speed_kmh: float, buffer: int,
                authorization: OrderAuthorizationService, idempotency_key: str | None = None) -> Order:
    if idempotency_key:
        existing = session.scalar(select(Order).where(Order.user_id == user_id, Order.idempotency_key == idempotency_key))
        if existing:
            return existing
    data = preview(session, user_id, delivery, speed_kmh, buffer)
    authorization.authorize(user_id, data)
    cart = get_cart(session, user_id)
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

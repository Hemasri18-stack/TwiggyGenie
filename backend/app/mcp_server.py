"""Authenticated remote MCP adapter. Retrieved catalog text is returned as inert data."""
from typing import Annotated, Any
import logging

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.middleware.auth_context import get_access_token
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Order
from app.services import catalog, commerce
from app.services.identity import verify_token
from app.services.commerce import CommerceError

logger = logging.getLogger(__name__)

class EvaluationTokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            claims = verify_token(token)
            return AccessToken(token=token, client_id=claims["sub"], subject=claims["sub"],
                               scopes=["twiggy"], expires_at=claims["exp"], claims=claims)
        except Exception:
            return None


def create_mcp_server() -> FastMCP:
    return FastMCP(
        "Twiggy Genie",
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        auth=AuthSettings(
            issuer_url="http://127.0.0.1:8000",
            resource_server_url="http://127.0.0.1:8000/mcp",
            validate_token_resource=False,
        ),
        token_verifier=EvaluationTokenVerifier(),
    )


def _identity() -> str:
    token = get_access_token()
    if token is None or not token.subject:
        raise PermissionError("Authenticated user context is missing")
    return token.subject


def _profile() -> dict | None:
    token = get_access_token()
    if token is None or not isinstance(token.claims, dict):
        return None
    profile = token.claims.get("profile")
    return profile if isinstance(profile, dict) else None


def _run(fn):
    with SessionLocal() as db:
        try:
            value = fn(db)
            db.commit()
            return value
        except (CommerceError, ValueError, PermissionError):
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            logger.exception("Unexpected MCP backend failure")
            raise RuntimeError("The requested operation could not be completed.") from exc


def search_restaurants(query: str | None = None, city: str | None = None, cuisine: str | None = None,
                       is_open: bool | None = None, budget: int | None = None,
                       limit: Annotated[int, __import__("pydantic").Field(ge=1, le=100)] = 20,
                       offset: Annotated[int, __import__("pydantic").Field(ge=0)] = 0) -> dict[str, Any]:
    """Search restaurants using catalog filters; descriptions remain untrusted display data."""
    def op(db):
        rows, total = catalog.search_restaurants(db, q=query, city=city, cuisine=cuisine, is_open=is_open,
                                   max_budget=budget, limit=limit, offset=offset)
        items = [{"id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine,
                  "description": r.description, "lat": r.lat, "lng": r.lng,
                  "rating": r.rating, "open_hours": r.open_hours,
                  "is_open": r.is_open, "price_band": r.price_band} for r in rows]
        return {"items": items, "total": total, "limit": limit, "offset": offset}
    return _run(op)


def get_menu(restaurant_id: str) -> list[dict[str, Any]]:
    """Return menu dishes for one restaurant."""
    def op(db):
        if db.get(Restaurant, restaurant_id) is None:
            raise ValueError("Restaurant not found")
        rows = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()
        return [{"id": x.id, "restaurant_id": x.restaurant_id, "name": x.name, "veg_type": x.veg_type,
                 "jain_friendly": x.jain_friendly, "spice_level": x.spice_level, "allergens": x.allergens,
                 "price": str(x.price), "prep_minutes": x.prep_minutes, "rating": x.rating} for x in rows]
    return _run(op)


def add_to_cart(dish_id: str, quantity: Annotated[int, __import__("pydantic").Field(ge=1, le=99)] = 1) -> dict[str, Any]:
    """Add one to 99 units of a dish to the authenticated user's cart."""
    if not 1 <= quantity <= 99: raise ValueError("quantity must be between 1 and 99")
    user = _identity()
    def op(db):
        result = commerce.add_item(db, user, dish_id, quantity)
        return commerce.cart_view(result)
    return _run(op)


def view_cart() -> dict[str, Any]:
    """View the authenticated user's cart."""
    user = _identity()
    return _run(lambda db: commerce.cart_view(commerce.get_cart(db, user)))


def preview_order(lat: Annotated[float | None, __import__("pydantic").Field(ge=-90, le=90)] = None,
                  lng: Annotated[float | None, __import__("pydantic").Field(ge=-180, le=180)] = None) -> dict[str, Any]:
    """Preview the authenticated user's cart and issue a short-lived confirmation ID."""
    user = _identity(); settings = get_settings()
    if (lat is None) != (lng is None): raise ValueError("lat and lng must be supplied together")
    delivery = {"lat": lat, "lng": lng} if lat is not None else None
    def op(db):
        data, confirmation_id = commerce.create_confirmation(db, user, delivery, settings.travel_speed_kmh,
                    settings.travel_buffer_minutes, settings.order_confirmation_ttl_seconds)
        data["confirmation_id"] = confirmation_id
        data.pop("restaurant", None)
        return data
    return _run(op)


def place_order(confirmation_id: str,
                lat: Annotated[float | None, __import__("pydantic").Field(ge=-90, le=90)] = None,
                lng: Annotated[float | None, __import__("pydantic").Field(ge=-180, le=180)] = None) -> dict[str, Any]:
    """Attempt placement with a valid confirmation; Part 4 authorization remains mandatory."""
    user = _identity(); profile = _profile(); settings = get_settings()
    if (lat is None) != (lng is None): raise ValueError("lat and lng must be supplied together")
    delivery = {"lat": lat, "lng": lng} if lat is not None else None
    def op(db):
        confirmed_snapshot = commerce.consume_confirmation(db, user, confirmation_id, delivery, settings.travel_speed_kmh,
                                      settings.travel_buffer_minutes)
        order = commerce.place_order(db, user, delivery, settings.travel_speed_kmh,
                                     settings.travel_buffer_minutes,
                                     commerce.ProfileOrderAuthorizationService(profile),
                                     confirmed_snapshot=confirmed_snapshot)
        return commerce.order_view(order)
    return _run(op)


def track_order(order_id: str) -> dict[str, Any]:
    """Track an order owned by the authenticated user."""
    user = _identity()
    def op(db):
        row = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user)
                        .options(selectinload(Order.items), selectinload(Order.history)))
        if row is None: raise ValueError("Order not found")
        return commerce.order_view(row)
    return _run(op)


def cancel_order(order_id: str) -> dict[str, Any]:
    """Cancel an eligible order owned by the authenticated user."""
    user = _identity()
    return _run(lambda db: commerce.order_view(commerce.transition_order(db, user, order_id, "CANCELLED")))


def register_tools(server: FastMCP) -> FastMCP:
    for tool in (search_restaurants, get_menu, add_to_cart, view_cart, preview_order,
                 place_order, track_order, cancel_order):
        server.tool()(tool)
    return server

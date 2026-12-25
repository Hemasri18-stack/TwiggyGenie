from decimal import Decimal

from sqlalchemy import select

from app.models.commerce import Cart, Order
from app.services.commerce import CommerceError, OrderAuthorizationService, add_item, cart_view, haversine_km, place_order, transition_order
from conftest import bearer_headers


def test_restaurant_and_dish_search(client):
    response = client.get("/api/v1/restaurants", params={"city": "Pune", "is_open": "true"})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    dishes = client.get("/api/v1/dishes", params={"veg_type": "veg", "jain_friendly": "true"})
    assert dishes.status_code == 200
    assert dishes.json()["items"][0]["id"] == "D1"


def test_allergen_filter_excludes_unknown_metadata(client):
    response = client.get("/api/v1/dishes", params={"allergen_free": "egg"})
    ids = {item["id"] for item in response.json()["items"]}
    assert ids == {"D3"}


def test_cart_decimal_total_and_user_isolation(client):
    headers = bearer_headers(client)
    bob_headers = bearer_headers(client)
    response = client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D2", "quantity": 2})
    assert response.status_code == 200
    assert response.json()["subtotal"] == "241.00"
    bob = client.get("/api/v1/cart", headers=bob_headers)
    assert bob.json()["items"] == []
    assert client.post("/api/v1/cart/items", headers=bob_headers,
                       json={"dish_id": "D1", "quantity": 1}).status_code == 200
    assert client.get("/api/v1/cart", headers=headers).json()["items"][0]["dish_id"] == "D2"


def test_cart_rejects_closed_and_cross_restaurant(client):
    headers = bearer_headers(client)
    assert client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D1", "quantity": 1}).status_code == 200
    assert client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D3", "quantity": 1}).status_code == 409


def test_invalid_quantity_and_dish_errors(client):
    headers = bearer_headers(client)
    assert client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D1", "quantity": 0}).status_code == 422
    assert client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "bad", "quantity": 1}).status_code == 404


def test_preview_and_eta(client):
    headers = bearer_headers(client)
    client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D1", "quantity": 2})
    response = client.post("/api/v1/orders/preview", headers=headers, json={"lat": 18.53, "lng": 73.86})
    assert response.status_code == 200
    data = response.json()
    assert data["subtotal"] == "200.00"
    assert data["eta_minutes"] == data["prep_minutes"] + data["travel_minutes"]
    assert data["travel_minutes"] > 0


def test_missing_authentication_is_rejected(client):
    assert client.get("/api/v1/cart").status_code == 401


def test_haversine_zero_distance():
    assert haversine_km(1, 2, 1, 2) == 0


def test_order_authorization_hook_blocks_default(session_factory):
    with session_factory.begin() as session:
        add_item(session, "alice", "D1", 1)
        try:
            place_order(session, "alice", None, 20, 5, OrderAuthorizationService())
        except CommerceError as exc:
            assert exc.status_code == 503
        else:
            raise AssertionError("Default authorization must block order placement")


def test_order_transitions_and_owner_scope(session_factory):
    class Allow:
        def authorize(self, user_id, preview_data, authorization_context=None):
            return None

    with session_factory.begin() as session:
        add_item(session, "alice", "D1", 1)
        order = place_order(session, "alice", None, 20, 5, Allow())
        order_id = order.id
    with session_factory.begin() as session:
        try:
            transition_order(session, "bob", order_id, "CANCELLED")
        except CommerceError as exc:
            assert exc.status_code == 404
        else:
            raise AssertionError("Cross-user order access must fail")
        transition_order(session, "alice", order_id, "CANCELLED")
        try:
            transition_order(session, "alice", order_id, "DELIVERED")
        except CommerceError as exc:
            assert exc.status_code == 409
        else:
            raise AssertionError("Invalid lifecycle transition must fail")

from decimal import Decimal

from sqlalchemy import select

from app.models.catalog import Restaurant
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


def test_add_cart_item_response_matches_immediate_cart_get(client):
    headers = bearer_headers(client)

    added = client.post("/api/v1/cart/items", headers=headers,
                        json={"dish_id": "D1", "quantity": 2})
    assert added.status_code == 200
    assert added.json()["items"] == [{
        "dish_id": "D1",
        "name": "Dosa",
        "quantity": 2,
        "unit_price": "100.00",
        "subtotal": "200.00",
    }]
    assert added.json()["subtotal"] == "200.00"
    assert added.json()["total"] == "200.00"

    current = client.get("/api/v1/cart", headers=headers)
    assert current.status_code == 200
    assert current.json() == added.json()


def test_same_restaurant_cart_keeps_distinct_lines_and_quantities(client, session_factory):
    headers = bearer_headers(client)
    with session_factory.begin() as session:
        session.get(Restaurant, "R2").is_open = True

    first = client.post("/api/v1/cart/items", headers=headers,
                        json={"dish_id": "D1", "quantity": 1})
    assert first.status_code == 200
    assert [(item["dish_id"], item["quantity"]) for item in first.json()["items"]] == [("D1", 1)]

    second = client.post("/api/v1/cart/items", headers=headers,
                         json={"dish_id": "D2", "quantity": 1})
    assert second.status_code == 200
    assert [(item["dish_id"], item["quantity"], item["unit_price"], item["subtotal"])
            for item in second.json()["items"]] == [
                ("D1", 1, "100.00", "100.00"),
                ("D2", 1, "120.50", "120.50"),
            ]
    assert second.json()["subtotal"] == "220.50"
    assert second.json()["total"] == "220.50"

    repeated = client.post("/api/v1/cart/items", headers=headers,
                           json={"dish_id": "D1", "quantity": 1})
    assert repeated.status_code == 200
    assert [(item["dish_id"], item["quantity"]) for item in repeated.json()["items"]] == [
        ("D1", 2), ("D2", 1),
    ]
    assert repeated.json()["items"][0]["subtotal"] == "200.00"
    assert repeated.json()["subtotal"] == "320.50"
    assert repeated.json()["total"] == "320.50"

    updated = client.patch("/api/v1/cart/items/D2", headers=headers, json={"quantity": 3})
    assert updated.status_code == 200
    assert [(item["dish_id"], item["quantity"]) for item in updated.json()["items"]] == [
        ("D1", 2), ("D2", 3),
    ]
    assert updated.json()["subtotal"] == "561.50"
    assert updated.json()["total"] == "561.50"

    removed = client.delete("/api/v1/cart/items/D1", headers=headers)
    assert removed.status_code == 200
    assert [(item["dish_id"], item["quantity"]) for item in removed.json()["items"]] == [("D2", 3)]
    assert removed.json()["subtotal"] == "361.50"

    # D3 belongs to another restaurant that is open in this test, isolating the
    # single-restaurant rule from the closed-restaurant guard.
    rejected = client.post("/api/v1/cart/items", headers=headers,
                           json={"dish_id": "D3", "quantity": 1})
    assert rejected.status_code == 409
    assert client.get("/api/v1/cart", headers=headers).json() == removed.json()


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
        from app.services.commerce import create_confirmation
        snapshot, _ = create_confirmation(session, "alice", None, 20, 5, 300)
        try:
            place_order(session, "alice", None, 20, 5, OrderAuthorizationService(), confirmed_snapshot=snapshot)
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
        from app.services.commerce import create_confirmation
        snapshot, _ = create_confirmation(session, "alice", None, 20, 5, 300)
        order = place_order(session, "alice", None, 20, 5, Allow(), confirmed_snapshot=snapshot)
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

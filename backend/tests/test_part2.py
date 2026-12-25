from app.services.identity import verify_token
from app.services.commerce import CommerceError, consume_confirmation, create_confirmation
from app.models.commerce import OrderConfirmation
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import socket
import threading
import time


def auth(client, **overrides):
    profile = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}
    profile.update(overrides)
    response = client.post("/api/eval/token", json=profile)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["token"]}, response.json()["token"]


def test_eval_token_fresh_identity_and_bearer_cart_isolation(client):
    a, token_a = auth(client)
    b, token_b = auth(client)
    assert verify_token(token_a)["sub"] != verify_token(token_b)["sub"]
    assert client.post("/api/v1/cart/items", headers=a, json={"dish_id": "D1", "quantity": 2}).status_code == 200
    assert client.get("/api/v1/cart", headers=b).json()["items"] == []
    assert client.get("/api/v1/cart", headers={"X-User-ID": "alice"}).status_code == 401


def test_eval_token_validation_and_invalid_bearer(client):
    assert client.post("/api/eval/token", json={"diet": "bad", "allergens": [], "city": "B", "budget": 20}).status_code == 422
    assert client.get("/api/v1/cart", headers={"Authorization": "Bearer forged"}).status_code == 401
    assert client.get("/api/v1/cart", headers={"Authorization": "Bearer !!!.%%%"}).status_code == 401


def test_confirmation_expiry_transfer_and_reuse(session_factory):
    with session_factory.begin() as db:
        from app.services.commerce import add_item
        add_item(db, "owner", "D1", 1)
    with session_factory.begin() as db:
        _, confirmation_id = create_confirmation(db, "owner", None, 20, 5, 30)
    with session_factory() as db:
        with __import__("pytest").raises(CommerceError):
            consume_confirmation(db, "other", confirmation_id, None, 20, 5)
    with session_factory.begin() as db:
        row = db.get(OrderConfirmation, confirmation_id)
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    with session_factory() as db:
        with __import__("pytest").raises(CommerceError):
            consume_confirmation(db, "owner", confirmation_id, None, 20, 5)


def test_consumed_confirmation_rejected_in_fresh_session(session_factory):
    from app.services.commerce import add_item
    with session_factory.begin() as db:
        add_item(db, "owner", "D1", 1)
    with session_factory.begin() as db:
        _, confirmation_id = create_confirmation(db, "owner", None, 20, 5, 30)
    with session_factory.begin() as db:
        consume_confirmation(db, "owner", confirmation_id, None, 20, 5)
    with session_factory() as db:
        with __import__("pytest").raises(CommerceError):
            consume_confirmation(db, "owner", confirmation_id, None, 20, 5)
        assert db.get(OrderConfirmation, confirmation_id).used is True


def test_concurrent_confirmation_replay_one_winner(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from app.database.base import Base
    from app.models.catalog import Dish, Restaurant
    from app.services.commerce import add_item

    engine = create_engine(f"sqlite:///{tmp_path / 'confirmation-race.db'}",
                           connect_args={"check_same_thread": False, "timeout": 15})
    with engine.connect() as connection:
        connection.execute(text("PRAGMA journal_mode=WAL"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory.begin() as db:
        db.add(Restaurant(id="R1", name="Cafe", city="Pune", cuisine="South Indian", description="Fresh",
                          lat=18.5, lng=73.8, rating=4, open_hours="10-22", is_open=True, price_band=1))
        db.add(Dish(id="D1", restaurant_id="R1", name="Dosa", veg_type="veg", jain_friendly=True,
                    spice_level=1, allergens=None, price=Decimal("100"), prep_minutes=10, rating=4))
    with factory.begin() as db:
        add_item(db, "owner", "D1", 1)
    with factory.begin() as db:
        _, confirmation_id = create_confirmation(db, "owner", None, 20, 5, 30)

    rendezvous = Barrier(2)
    monkeypatch.setattr("app.services.commerce._before_confirmation_consume_update", rendezvous.wait)

    def worker():
        with factory() as db:
            try:
                consume_confirmation(db, "owner", confirmation_id, None, 20, 5)
                db.commit()
                return "consumed"
            except CommerceError:
                db.rollback()
                return "rejected"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: worker(), range(2)))
        assert outcomes.count("consumed") == 1
        assert outcomes.count("rejected") == 1
        with factory() as db:
            confirmation = db.get(OrderConfirmation, confirmation_id)
            assert confirmation.used is True
    finally:
        engine.dispose()


def test_mcp_internal_error_is_normalized():
    from app.mcp_server import _run
    with __import__("pytest").raises(RuntimeError) as error:
        _run(lambda _db: (_ for _ in ()).throw(Exception("secret SQL password")))
    assert "secret SQL password" not in str(error.value)


def test_confirmation_bound_to_cart_and_fails_closed(client):
    headers, _ = auth(client)
    client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D1", "quantity": 1})
    preview_response = client.post("/api/v1/orders/preview", headers=headers)
    assert preview_response.status_code == 200, preview_response.text
    preview = preview_response.json()
    assert preview["confirmation_id"]
    client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D2", "quantity": 1})
    response = client.post("/api/v1/orders", headers=headers,
                           json={"confirmation_id": preview["confirmation_id"]})
    assert response.status_code == 409
    assert client.get("/api/v1/orders", headers=headers).json() == []


def test_confirmation_reaches_default_deny_authorizer(client):
    headers, _ = auth(client)
    client.post("/api/v1/cart/items", headers=headers, json={"dish_id": "D1", "quantity": 1})
    preview_response = client.post("/api/v1/orders/preview", headers=headers)
    assert preview_response.status_code == 200, preview_response.text
    preview = preview_response.json()
    response = client.post("/api/v1/orders", headers=headers,
                           json={"confirmation_id": preview["confirmation_id"]})
    assert response.status_code == 503
    assert "authorization integration is not configured" in response.text.lower()
    assert "TypeError" not in response.text
    assert client.get("/api/v1/orders", headers=headers).json() == []


def test_catalog_details_and_menu(client):
    assert client.get("/api/v1/restaurants/R1").status_code == 200
    assert len(client.get("/api/v1/restaurants/R1/menu").json()) == 2
    assert client.get("/api/v1/dishes/D1").status_code == 200
    assert client.get("/api/v1/restaurants/missing").status_code == 404
    assert client.get("/api/v1/dishes/missing").status_code == 404


def test_mcp_endpoint_requires_auth(client):
    payload = {"jsonrpc":"2.0", "id":1, "method":"initialize",
                                         "params":{"protocolVersion":"2025-03-26", "capabilities":{},
                                                   "clientInfo":{"name":"test","version":"1"}}}
    assert client.post("/mcp/", json=payload).status_code == 401
    assert client.post("/mcp/", json=payload, headers={"Authorization":"Bearer invalid"}).status_code == 401


@__import__("pytest").mark.anyio
async def test_mcp_streamable_initialization_and_tool_discovery(client):
    import httpx
    import uvicorn
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from app.api.routes import eval_router, router
    from app.database.session import get_db
    from app.main import create_app

    mcp_app = create_app()

    def override_db():
        factory = client.app.dependency_overrides[get_db]
        yield from factory()

    mcp_app.dependency_overrides[get_db] = override_db
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(mcp_app, host="127.0.0.1", port=port,
                                           log_level="error", lifespan="on"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 10
        while not server.started and time.time() < deadline:
            time.sleep(0.02)
        assert server.started, "Uvicorn did not start"
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as public_client:
            token_response = await public_client.post("/api/eval/token", json={
                "diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500})
            assert token_response.status_code == 200, token_response.text
            token = token_response.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", headers=headers) as http_client:
            async with streamable_http_client(f"http://127.0.0.1:{port}/mcp/", http_client=http_client) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {tool.name for tool in tools.tools}
                    assert names == {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
                                     "preview_order", "place_order", "track_order", "cancel_order"}
                    result = await session.call_tool("add_to_cart", {"dish_id": "D1", "quantity": 1})
                    assert not result.isError
                    cart_response = await http_client.get("/api/v1/cart")
                    assert cart_response.status_code == 200
                    cart = cart_response.json()
                    assert cart["items"][0]["dish_id"] == "D1"
                    assert (await session.call_tool("add_to_cart", {"dish_id":"D1", "quantity":0})).isError
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        assert not thread.is_alive(), "Uvicorn did not shut down cleanly"

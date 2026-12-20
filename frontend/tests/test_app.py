import app as service
import pytest
import requests


class Reply:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


@pytest.fixture
def client():
    return service.app.test_client()


def test_health(client):
    assert client.get("/healthz").get_json()["status"] == "ok"


def test_index_lists_products(client, monkeypatch):
    monkeypatch.setattr(service, "fetch", lambda _: [
        {"id": 1, "name": "<b>Mouse</b>", "price": 3200, "stock": 9}])
    page = client.get("/").get_data(as_text=True)
    assert "Rs 3,200" in page
    assert "&lt;b&gt;Mouse" in page  # names are escaped


def test_index_when_products_are_down(client, monkeypatch):
    def down(_):
        raise requests.ConnectionError()
    monkeypatch.setattr(service, "fetch", down)
    assert client.get("/").status_code == 503


def test_orders_page(client, monkeypatch):
    monkeypatch.setattr(service, "fetch", lambda _: [])
    assert b"No orders yet" in client.get("/orders").data


def test_buy_redirects_to_orders(client, monkeypatch):
    monkeypatch.setattr(service.requests, "post", lambda *a, **k: Reply(201, {"id": 7}))
    response = client.post("/buy", data={"product_id": "1", "quantity": "2"})
    assert response.status_code == 303
    assert response.location == "/orders?placed=7"


def test_buy_shows_stock_error(client, monkeypatch):
    monkeypatch.setattr(service.requests, "post",
                        lambda *a, **k: Reply(409, {"error": "not enough stock"}))
    response = client.post("/buy", data={"product_id": "1", "quantity": "2"})
    assert response.status_code == 409
    assert b"not enough stock" in response.data


def test_buy_rejects_text_quantity(client):
    assert client.post("/buy", data={"product_id": "1", "quantity": "x"}).status_code == 400


def test_buy_when_order_service_fails(client, monkeypatch):
    monkeypatch.setattr(service.requests, "post", lambda *a, **k: Reply(500, {}))
    assert client.post("/buy", data={"product_id": "1", "quantity": "1"}).status_code == 503

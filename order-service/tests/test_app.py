import app as service
import pytest
import requests


class Reply:
    def __init__(self, status, body):
        self.status_code, self._body, self.ok = status, body, status < 400

    def json(self):
        return self._body


@pytest.fixture
def client():
    return service.app.test_client()


@pytest.fixture
def products(monkeypatch):
    calls = []

    def call(product_id, action, quantity):
        calls.append((product_id, action, quantity))
        return Reply(200, {"id": product_id, "name": "Mouse", "price": 3200, "stock": 5})
    monkeypatch.setattr(service, "call_products", call)
    return calls


def test_health(client):
    assert client.get("/healthz").status_code == 200


def test_create_order_reserves_stock_and_totals_price(client, products, monkeypatch):
    saved = []

    def save(sql, params=()):
        saved.append(params)
        return [{"id": 1, "product_name": "Mouse", "quantity": 2, "total": params[3]}]
    monkeypatch.setattr(service, "query", save)
    response = client.post("/orders", json={"product_id": 4, "quantity": 2})
    assert response.status_code == 201
    assert response.get_json()["total"] == 6400
    assert products == [(4, "reserve", 2)]
    assert saved == [(4, "Mouse", 2, 6400)]


@pytest.mark.parametrize("body", [{}, {"product_id": 1}, {"product_id": "1", "quantity": 1}])
def test_bad_request(client, products, body):
    assert client.post("/orders", json=body).status_code == 400
    assert products == []


@pytest.mark.parametrize("status", [400, 404, 409])
def test_product_errors_are_passed_on(client, monkeypatch, status):
    monkeypatch.setattr(service, "call_products", lambda *_: Reply(status, {"error": "no"}))
    assert client.post("/orders", json={"product_id": 1, "quantity": 1}).status_code == status


def test_product_service_down(client, monkeypatch):
    def down(*_):
        raise requests.ConnectionError()
    monkeypatch.setattr(service, "call_products", down)
    assert client.post("/orders", json={"product_id": 1, "quantity": 1}).status_code == 503


def test_stock_is_released_when_order_cannot_be_saved(client, products, monkeypatch):
    def broken(*_):
        raise RuntimeError("db down")
    monkeypatch.setattr(service, "query", broken)
    assert client.post("/orders", json={"product_id": 4, "quantity": 2}).status_code == 500
    assert products == [(4, "reserve", 2), (4, "release", 2)]

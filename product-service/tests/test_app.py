import app as service
import pytest

ITEM = {"id": 1, "name": "Mouse", "price": 3200, "stock": 9}


@pytest.fixture
def client():
    return service.app.test_client()


def fake_query(monkeypatch, *results):
    calls, queue = [], list(results)

    def run(sql, params=()):
        calls.append((sql, params))
        return queue.pop(0)
    monkeypatch.setattr(service, "query", run)
    return calls


def test_health(client):
    assert client.get("/healthz").status_code == 200


def test_not_ready_when_database_is_down(client, monkeypatch):
    def broken(*_):
        raise RuntimeError("db down")
    monkeypatch.setattr(service, "query", broken)
    assert client.get("/readyz").status_code == 503


def test_list_products(client, monkeypatch):
    fake_query(monkeypatch, [ITEM])
    assert client.get("/products").get_json() == [ITEM]


def test_reserve_takes_stock(client, monkeypatch):
    calls = fake_query(monkeypatch, [ITEM])
    response = client.post("/products/1/reserve", json={"quantity": 3})
    assert response.status_code == 200
    assert calls[0][1] == (3, 1, 3)


@pytest.mark.parametrize("quantity", [0, -1, 1001, "2", 1.5, True, None])
def test_reserve_rejects_bad_quantity(client, monkeypatch, quantity):
    calls = fake_query(monkeypatch)
    assert client.post("/products/1/reserve", json={"quantity": quantity}).status_code == 400
    assert calls == []


def test_reserve_not_enough_stock(client, monkeypatch):
    fake_query(monkeypatch, [], [{"id": 1}])
    assert client.post("/products/1/reserve", json={"quantity": 99}).status_code == 409


def test_reserve_unknown_product(client, monkeypatch):
    fake_query(monkeypatch, [], [])
    assert client.post("/products/77/reserve", json={"quantity": 1}).status_code == 404


def test_release_returns_stock(client, monkeypatch):
    calls = fake_query(monkeypatch, [ITEM])
    assert client.post("/products/1/release", json={"quantity": 2}).status_code == 200
    assert calls[0][1] == (2, 1)


def test_metrics_exposed(client):
    assert b"flask_http_request" in client.get("/metrics").data

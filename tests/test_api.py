from fastapi.testclient import TestClient

from app.api.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_products_returns_eight_products():
    response = client.get("/products")
    assert response.status_code == 200
    assert len(response.json()) == 8

def test_stock_of_hydraulic_pump():
    response = client.get("/products/5/stock")
    assert response.status_code == 200
    data = response.json()
    assert data["quantity"] == 3
    assert data["reserved_quantity"] == 2
    assert data["available_quantity"] == 1


def test_stock_of_electric_motor():
    response = client.get("/products/3/stock")
    assert response.status_code == 200
    assert response.json()["available_quantity"] == 10


def test_stock_of_unknown_product_returns_404():
    response = client.get("/products/99/stock")
    assert response.status_code == 404


def test_suppliers_are_sorted_cheapest_first():
    response = client.get("/products/4/suppliers")
    assert response.status_code == 200
    offers = response.json()["offers"]
    assert len(offers) == 2
    assert offers[0]["supplier_name"] == "Shenzhen Bearings Co."
    assert offers[0]["price"] == 3.0
    assert offers[1]["price"] == 3.9


def test_suppliers_of_unknown_product_returns_404():
    response = client.get("/products/99/suppliers")
    assert response.status_code == 404

def test_list_stock_returns_all_products():
    response = client.get("/stock")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 8
    pump = [i for i in items if i["product_id"] == 5][0]
    assert pump["available_quantity"] == 1
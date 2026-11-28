import shutil

import pytest
from fastapi.testclient import TestClient

from app.api import main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    # copy the real data to a temporary folder, start with no orders
    shutil.copytree(main.DATA_DIR, tmp_path, dirs_exist_ok=True)
    (tmp_path / "purchase_orders.json").write_text("[]")
    # make the API use the temporary copy during the test
    monkeypatch.setattr(main, "DATA_DIR", tmp_path)


def create_order(partner_id=105, product_id=5, quantity=3):
    return client.post(
        "/purchase_orders",
        json={
            "partner_id": partner_id,
            "lines": [{"product_id": product_id, "quantity": quantity}],
        },
    )


def test_create_draft_order():
    response = create_order()
    assert response.status_code == 201
    order = response.json()
    assert order["name"] == "PO00001"
    assert order["state"] == "draft"
    assert order["amount_total"] == 645


def test_read_created_order():
    create_order()
    response = client.get("/purchase_orders/1")
    assert response.status_code == 200
    assert response.json()["partner_id"] == 105


def test_confirm_order():
    create_order()
    response = client.post("/purchase_orders/1/confirm")
    assert response.status_code == 200
    assert response.json()["state"] == "confirmed"


def test_confirm_twice_is_rejected():
    create_order()
    client.post("/purchase_orders/1/confirm")
    response = client.post("/purchase_orders/1/confirm")
    assert response.status_code == 400


def test_supplier_that_does_not_sell_product_is_rejected():
    response = create_order(partner_id=102, product_id=5)
    assert response.status_code == 400


def test_below_minimum_quantity_is_rejected():
    response = create_order(partner_id=101, product_id=1, quantity=100)
    assert response.status_code == 400


def test_unknown_supplier_returns_404():
    response = create_order(partner_id=999)
    assert response.status_code == 404


def test_zero_quantity_returns_422():
    response = create_order(quantity=0)
    assert response.status_code == 422


def test_rejected_orders_are_not_saved():
    create_order(partner_id=102, product_id=5)
    response = client.get("/purchase_orders")
    assert response.json() == []


def test_unknown_order_returns_404():
    response = client.get("/purchase_orders/99")
    assert response.status_code == 404
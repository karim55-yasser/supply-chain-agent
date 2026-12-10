import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Mock ERP API")

# Project root -> data/erp
DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "erp"


def load_json(filename: str):
    with open(DATA_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


def save_json(filename: str, data):
    with open(DATA_DIR / filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


class OrderLineIn(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)


class PurchaseOrderIn(BaseModel):
    partner_id: int
    lines: list[OrderLineIn] = Field(min_length=1)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/products")
def list_products():
    return load_json("products.json")


@app.get("/products/{product_id}/stock")
def get_stock(product_id: int):
    # 1) find the product
    product = None
    for p in load_json("products.json"):
        if p["id"] == product_id:
            product = p

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    # 2) add up the stock records of this product
    on_hand = 0
    reserved = 0
    for s in load_json("stock.json"):
        if s["product_id"] == product_id:
            on_hand += s["quantity"]
            reserved += s["reserved_quantity"]

    # 3) available = on hand - reserved
    return {
        "product_id": product_id,
        "name": product["name"],
        "uom": product["uom"],
        "quantity": on_hand,
        "reserved_quantity": reserved,
        "available_quantity": on_hand - reserved,
    }

@app.get("/products/{product_id}/suppliers")
def get_product_suppliers(product_id: int):
    # 1) make sure the product exists
    product = None
    for p in load_json("products.json"):
        if p["id"] == product_id:
            product = p

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    # 2) build a lookup: supplier id -> supplier record
    suppliers = {}
    for s in load_json("suppliers.json"):
        suppliers[s["id"]] = s

    # 3) join prices with supplier details
    offers = []
    for row in load_json("supplier_prices.json"):
        if row["product_id"] == product_id:
            supplier = suppliers[row["partner_id"]]
            offers.append(
                {
                    "supplier_id": supplier["id"],
                    "supplier_name": supplier["name"],
                    "country": supplier["country"],
                    "price": row["price"],
                    "min_qty": row["min_qty"],
                    "delay_days": row["delay"],
                    "payment_term": supplier["payment_term"],
                }
            )

    # 4) cheapest first
    offers.sort(key=lambda o: o["price"])

    return {"product_id": product_id, "name": product["name"], "offers": offers}

@app.post("/purchase_orders", status_code=201)
def create_purchase_order(order: PurchaseOrderIn):
    # 1) the supplier must exist
    supplier = None
    for s in load_json("suppliers.json"):
        if s["id"] == order.partner_id:
            supplier = s

    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    products = {}
    for p in load_json("products.json"):
        products[p["id"]] = p

    prices = load_json("supplier_prices.json")

    lines = []
    total = 0
    for line in order.lines:
        # 2) the product must exist
        if line.product_id not in products:
            raise HTTPException(
                status_code=404, detail=f"Product {line.product_id} not found"
            )

        # 3) this supplier must sell this product
        offer = None
        for row in prices:
            if (
                row["product_id"] == line.product_id
                and row["partner_id"] == order.partner_id
            ):
                offer = row

        if offer is None:
            raise HTTPException(
                status_code=400,
                detail=f"Supplier {order.partner_id} does not sell product {line.product_id}",
            )

        # 4) respect the supplier's minimum quantity
        if line.quantity < offer["min_qty"]:
            raise HTTPException(
                status_code=400,
                detail=f"Minimum quantity for product {line.product_id} is {offer['min_qty']}",
            )

        # price comes from the system, never from the caller
        subtotal = line.quantity * offer["price"]
        total += subtotal
        lines.append(
            {
                "product_id": line.product_id,
                "quantity": line.quantity,
                "price_unit": offer["price"],
                "subtotal": round(subtotal, 2),
            }
        )

    # build the draft order and save it
    orders = load_json("purchase_orders.json")
    new_order = {
        "id": len(orders) + 1,
        "name": f"PO{len(orders) + 1:05d}",
        "partner_id": order.partner_id,
        "state": "draft",
        "order_lines": lines,
        "amount_total": round(total, 2),
    }
    orders.append(new_order)
    save_json("purchase_orders.json", orders)

    return new_order

@app.get("/purchase_orders")
def list_purchase_orders():
    return load_json("purchase_orders.json")

@app.get("/stock")
def list_stock():
    products = load_json("products.json")
    records = load_json("stock.json")

    result = []
    for p in products:
        on_hand = 0
        reserved = 0
        for s in records:
            if s["product_id"] == p["id"]:
                on_hand += s["quantity"]
                reserved += s["reserved_quantity"]
        result.append(
            {
                "product_id": p["id"],
                "default_code": p["default_code"],
                "name": p["name"],
                "uom": p["uom"],
                "quantity": on_hand,
                "reserved_quantity": reserved,
                "available_quantity": on_hand - reserved,
            }
        )
    return result

@app.get("/purchase_orders/{order_id}")
def get_purchase_order(order_id: int):
    for o in load_json("purchase_orders.json"):
        if o["id"] == order_id:
            return o

    raise HTTPException(status_code=404, detail="Purchase order not found")

@app.post("/purchase_orders/{order_id}/confirm")
def confirm_purchase_order(order_id: int):
    orders = load_json("purchase_orders.json")

    for o in orders:
        if o["id"] == order_id:
            # only a draft can be confirmed
            if o["state"] != "draft":
                raise HTTPException(
                    status_code=400,
                    detail=f"Only draft orders can be confirmed (current state: {o['state']})",
                )

            o["state"] = "confirmed"
            save_json("purchase_orders.json", orders)
            return o

    raise HTTPException(status_code=404, detail="Purchase order not found")
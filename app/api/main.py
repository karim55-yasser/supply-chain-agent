import json
from pathlib import Path

from fastapi import FastAPI, HTTPException

app = FastAPI(title="Mock ERP API")

# Project root -> data/erp
DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "erp"


def load_json(filename: str):
    with open(DATA_DIR / filename, encoding="utf-8") as f:
        return json.load(f)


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
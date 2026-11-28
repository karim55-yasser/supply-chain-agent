import httpx

API_URL = "http://127.0.0.1:8000"


def call_api(method: str, path: str, json=None):
    try:
        response = httpx.request(method, API_URL + path, json=json, timeout=10)
    except httpx.RequestError:
        return {"ok": False, "error": "ERP API is not reachable"}

    if response.status_code >= 400:
        detail = response.json().get("detail", "Unknown error")
        return {"ok": False, "status": response.status_code, "error": detail}

    return {"ok": True, "data": response.json()}


def list_products():
    """List all products with their ids, codes, names and units."""
    return call_api("GET", "/products")


def check_stock(product_id: int):
    """Get on-hand, reserved and available quantity of one product."""
    return call_api("GET", f"/products/{product_id}/stock")


def lookup_suppliers(product_id: int):
    """Get supplier offers (price, minimum quantity, lead time) for one product, cheapest first."""
    return call_api("GET", f"/products/{product_id}/suppliers")


def draft_purchase_order(partner_id: int, lines: list):
    """Create a DRAFT purchase order. lines is a list of
    {"product_id": int, "quantity": number}. Prices come from the system.
    The order is never confirmed by this tool."""
    return call_api(
        "POST", "/purchase_orders", json={"partner_id": partner_id, "lines": lines}
    )


def get_purchase_order(order_id: int):
    """Read one purchase order by its id."""
    return call_api("GET", f"/purchase_orders/{order_id}")


def search_policies(question: str):
    """Search the company policy documents and return the most relevant sections."""
    from app.rag.search import search_policies as rag_search
    from app.rag.store import COLLECTION, build_index, client

    if not client.collection_exists(COLLECTION):
        build_index()

    return {"ok": True, "data": rag_search(question)}
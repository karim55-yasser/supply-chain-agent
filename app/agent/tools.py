import time

import httpx
from langgraph.types import interrupt
from app.core.config import settings

API_URL = settings.erp_api_url 
RETRY_STATUS = {502, 503, 504}


def call_api(method: str, path: str, json=None):
    # only GET is retried: repeating a POST could create duplicate orders
    attempts = 3 if method == "GET" else 1

    for attempt in range(attempts):
        last_try = attempt == attempts - 1
        try:
            response = httpx.request(method, API_URL + path, json=json, timeout=10)
        except httpx.RequestError:
            if not last_try:
                time.sleep(0.5 * 2**attempt)
                continue
            return {"ok": False, "error": "ERP API is not reachable"}

        if response.status_code in RETRY_STATUS and not last_try:
            time.sleep(0.5 * 2**attempt)
            continue

        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", "Unknown error")
            except ValueError:
                detail = "Unknown error"
            return {"ok": False, "status": response.status_code, "error": detail}

        return {"ok": True, "data": response.json()}


def list_products():
    """List all products with their ids, codes, names and units."""
    return call_api("GET", "/products")


def list_stock():
    """Get on-hand, reserved and available quantity of ALL products in one call."""
    return call_api("GET", "/stock")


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


APPROVAL_LIMITS = [
    (500, "buyer"),
    (5000, "department_manager"),
    (20000, "procurement_director"),
]
ROLE_RANK = {"buyer": 1, "department_manager": 2, "procurement_director": 3, "cfo": 4}


def required_approver(amount: float) -> str:
    for limit, role in APPROVAL_LIMITS:
        if amount <= limit:
            return role
    return "cfo"


def request_order_confirmation(order_id: int):
    """Ask an authorized human to approve and confirm a DRAFT purchase order.
    The order is confirmed only if the human approves and has a high enough role."""
    order = call_api("GET", f"/purchase_orders/{order_id}")
    if not order["ok"]:
        return order

    needed = required_approver(order["data"]["amount_total"])

    # execution stops here until a human decides
    decision = interrupt(
        {
            "action": "confirm_purchase_order",
            "order": order["data"],
            "required_approver": needed,
        }
    )

    if not isinstance(decision, dict) or decision.get("approved") is not True:
        return {"ok": False, "error": "Rejected by the human reviewer. The order stays a draft."}

    if ROLE_RANK.get(decision.get("role"), 0) < ROLE_RANK[needed]:
        return {
            "ok": False,
            "error": f"Approver role '{decision.get('role')}' is not enough. "
            f"This amount needs '{needed}'. The order stays a draft.",
        }

    return call_api("POST", f"/purchase_orders/{order_id}/confirm")
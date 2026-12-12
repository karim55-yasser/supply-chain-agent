import os
import httpx
import streamlit as st

AGENT_API = os.getenv("AGENT_API_URL", "http://127.0.0.1:8001")
APPROVER_ROLES = ["buyer", "department_manager", "procurement_director", "cfo"]

st.set_page_config(page_title="Supply Chain Assistant", page_icon="📦")
st.title("Supply Chain Assistant")

with st.sidebar:
    st.header("Simulated login")
    role = st.selectbox("Your role", ["viewer", "buyer"], index=1)
    approver_role = st.selectbox(
        "Approver role (used when you approve an order)", APPROVER_ROLES, index=1
    )
    st.caption("Roles are simulated. A real deployment would take them from a login system.")
    if st.button("Clear conversation"):
        st.session_state.clear()
        st.rerun()

if "history" not in st.session_state:
    st.session_state.history = []
if "pending" not in st.session_state:
    st.session_state.pending = None


def call_agent(path: str, payload: dict):
    try:
        response = httpx.post(AGENT_API + path, json=payload, timeout=120)
    except httpx.RequestError:
        return None, "The agent service is not reachable."
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", "Unknown error")
        except ValueError:
            detail = "Unknown error"
        return None, detail
    return response.json(), None


def handle(data: dict):
    if data["status"] == "needs_approval":
        st.session_state.pending = data
    else:
        st.session_state.pending = None
        st.session_state.history.append(
            ("assistant", data["answer"], data.get("tools_used", []))
        )


for who, text, tools in st.session_state.history:
    with st.chat_message(who):
        st.write(text)
        if tools:
            st.caption("Tools used: " + ", ".join(tools))

pending = st.session_state.pending
if pending:
    request = pending["approval"]
    order = request["order"]
    decision = None
    with st.chat_message("assistant"):
        st.warning("Human approval required")
        st.write(
            f"Order **{order['name']}** | supplier {order['partner_id']} | "
            f"total **${order['amount_total']}**"
        )
        st.write(
            f"Required approver: **{request['required_approver']}** | "
            f"you approve as: **{approver_role}**"
        )
        st.dataframe(order["order_lines"])
        col1, col2 = st.columns(2)
        if col1.button("Approve"):
            decision = True
        if col2.button("Reject"):
            decision = False

    if decision is not None:
        data, error = call_agent(
            f"/chat/{pending['thread_id']}/decision",
            {"approved": decision, "approver_role": approver_role},
        )
        if error:
            st.session_state.pending = None
            st.session_state.history.append(("assistant", f"Error: {error}", []))
        else:
            handle(data)
        st.rerun()

question = st.chat_input(
    "Ask about stock, suppliers, policies or orders", disabled=pending is not None
)
if question:
    st.session_state.history.append(("user", question, []))
    with st.spinner("Thinking..."):
        data, error = call_agent("/chat", {"question": question, "role": role})
    if error:
        st.session_state.history.append(("assistant", f"Error: {error}", []))
    else:
        handle(data)
    st.rerun()
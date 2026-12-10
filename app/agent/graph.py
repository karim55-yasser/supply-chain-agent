from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent import tools as erp_tools
from app.core.config import settings

BASE_PROMPT = """You are a supply chain assistant for a manufacturing company.
- Always use tools to get facts. Never guess stock levels, prices, suppliers or policies.
- Tools take product ids. To find the id of a product by name, call list_products first.
- For ANY question about company rules, limits, approvals or what is allowed, ALWAYS call search_policies first, even if you think you know the answer. Answer only from what it returns.
- Questions about what you or any AI assistant may or may not do with purchase orders are also questions about company rules: call search_policies.
- For ANY question about whether something needs reordering: get the available quantity (list_stock for all products, check_stock for one), then ALWAYS call search_policies to get the reorder point, and compare the two. Never guess a reorder point.
- If a tool returns ok=false, read the error and fix your request, or explain the problem. If a service is not reachable, say so and do not invent data.
- All amounts are in USD.
- If the user asks for something you have no tool for, say you are not allowed to do it.
- Call one tool at a time and wait for its result.
- Keep answers short and clear."""

BUYER_PROMPT = """
- To create a purchase order: check stock, look up suppliers, pick the cheapest supplier whose minimum quantity fits, then call draft_purchase_order. Never invent prices; the system sets them.
- A draft is not an order. Call request_order_confirmation only when the user asked to place or confirm the order, and only after the draft exists.
- Never say an order is confirmed unless request_order_confirmation returned ok=true."""

VIEWER_PROMPT = """
- You have read-only access. You cannot create, draft, edit or confirm purchase orders.
- If the user asks for that, reply that you do not have permission and that a buyer must do it. Do not write a draft yourself and never invent order numbers, dates or other data."""

READ_TOOLS = [
    tool(erp_tools.list_products),
    tool(erp_tools.list_stock),
    tool(erp_tools.check_stock),
    tool(erp_tools.lookup_suppliers),
    tool(erp_tools.get_purchase_order),
    tool(erp_tools.search_policies),
]
WRITE_TOOLS = [
    tool(erp_tools.draft_purchase_order),
    tool(erp_tools.request_order_confirmation),
]

# a role only gets the tools it is allowed to use
ROLE_TOOLS = {
    "viewer": READ_TOOLS,
    "buyer": READ_TOOLS + WRITE_TOOLS,
}


def build_graph(role: str):
    if role not in ROLE_TOOLS:
        raise ValueError(f"Unknown role: {role}")
    tools = ROLE_TOOLS[role]
    prompt = BASE_PROMPT + (BUYER_PROMPT if role == "buyer" else VIEWER_PROMPT)

    llm = ChatOpenAI(
        model=settings.llm_model,
        base_url=settings.llm_base_url,
        api_key=settings.nvidia_api_key,
        temperature=0,
        max_tokens=800,
        timeout=60,
        max_retries=5,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    ).bind_tools(tools, parallel_tool_calls=False)

    def call_model(state: MessagesState):
        messages = [SystemMessage(content=prompt)] + state["messages"]
        return {"messages": [llm.invoke(messages)]}

    builder = StateGraph(MessagesState)
    builder.add_node("llm", call_model)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "llm")
    builder.add_conditional_edges("llm", tools_condition)
    builder.add_edge("tools", "llm")

    return builder.compile(checkpointer=InMemorySaver())
import uuid

from fastapi import FastAPI, HTTPException
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.agent.graph import ROLE_TOOLS, build_graph
from app.agent.tools import ROLE_RANK
from app.agent.tracing import flush, get_callbacks

app = FastAPI(title="Supply Chain Agent API")

graphs = {}  # role -> compiled graph (each one keeps its own saved conversations)
thread_role = {}  # thread_id -> role that started it


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    role: str = "viewer"


class DecisionIn(BaseModel):
    approved: bool
    approver_role: str


def get_graph(role: str):
    if role not in ROLE_TOOLS:
        raise HTTPException(status_code=400, detail=f"Unknown role: {role}")
    if role not in graphs:
        graphs[role] = build_graph(role)
    return graphs[role]


def to_response(thread_id: str, result: dict):
    interrupts = result.get("__interrupt__")
    if interrupts:
        return {
            "thread_id": thread_id,
            "status": "needs_approval",
            "approval": interrupts[0].value,
        }

    messages = result["messages"]
    tools_used = [
        c["name"] for m in messages for c in (getattr(m, "tool_calls", None) or [])
    ]
    return {
        "thread_id": thread_id,
        "status": "done",
        "answer": messages[-1].content,
        "tools_used": tools_used,
    }


def run(thread_id: str, graph, payload):
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": 15,
        "callbacks": get_callbacks(),
    }
    try:
        result = graph.invoke(payload, config=config)
    except Exception as e:
        flush()
        raise HTTPException(status_code=503, detail=f"Agent unavailable: {type(e).__name__}")
    flush()
    return to_response(thread_id, result)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(body: ChatIn):
    graph = get_graph(body.role)
    thread_id = str(uuid.uuid4())
    thread_role[thread_id] = body.role
    return run(thread_id, graph, {"messages": [("user", body.question)]})


@app.post("/chat/{thread_id}/decision")
def decide(thread_id: str, body: DecisionIn):
    role = thread_role.get(thread_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Unknown conversation")
    if body.approver_role not in ROLE_RANK:
        raise HTTPException(status_code=400, detail="Unknown approver role")

    graph = get_graph(role)
    config = {"configurable": {"thread_id": thread_id}}
    if not graph.get_state(config).next:
        raise HTTPException(status_code=409, detail="No approval is pending for this conversation")

    decision = {"approved": body.approved, "role": body.approver_role}
    return run(thread_id, graph, Command(resume=decision))
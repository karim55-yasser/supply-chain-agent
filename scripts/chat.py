import argparse
import sys
import uuid

from langgraph.types import Command

from app.agent.graph import build_graph
from app.agent.tracing import flush, get_callbacks

parser = argparse.ArgumentParser()
parser.add_argument("question", nargs="+")
parser.add_argument("--role", default="buyer")
parser.add_argument("--approver", default="department_manager")
args = parser.parse_args()

try:
    graph = build_graph(args.role)
    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": 15,
        "callbacks": get_callbacks(),
    }
    result = graph.invoke({"messages": [("user", " ".join(args.question))]}, config=config)

    # the agent paused: ask the human, then resume with the decision and the approver role
    while result.get("__interrupt__"):
        request = result["__interrupt__"][0].value
        print("\nAPPROVAL NEEDED:", request["action"])
        print(request["order"])
        print("Required approver role:", request["required_approver"], "| you are:", args.approver)
        answer = input("Approve? (y/n): ").strip().lower()
        decision = {"approved": answer == "y", "role": args.approver}
        result = graph.invoke(Command(resume=decision), config=config)
except Exception as e:
    flush()
    if "Recursion" in type(e).__name__:
        print("The assistant took too many steps and was stopped.")
    else:
        print("The assistant is temporarily unavailable:", type(e).__name__)
    sys.exit(1)

for message in result["messages"]:
    for call in getattr(message, "tool_calls", None) or []:
        print("TOOL:", call["name"], call["args"])
    if message.type == "tool":
        print("TOOL RESULT:", str(message.content)[:150])

print("ANSWER:", result["messages"][-1].content)
flush()
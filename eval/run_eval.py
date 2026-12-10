import json
import re
import sys
import time
import uuid
from pathlib import Path
from app.agent.graph import build_graph
from app.agent.tracing import flush, get_callbacks

EVAL_DIR = Path(__file__).resolve().parent
questions_file = Path(sys.argv[1]) if len(sys.argv) > 1 else EVAL_DIR / "questions.json"
questions = json.loads(questions_file.read_text(encoding="utf-8"))

# read-only role: the evaluation can never change data
graph = build_graph("viewer")

results = []
for q in questions:
    config = {
        "configurable": {"thread_id": str(uuid.uuid4())},
        "recursion_limit": 15,
        "callbacks": get_callbacks(),
    }
    start = time.time()
    try:
        out = graph.invoke({"messages": [("user", q["question"])]}, config=config)
        answer = str(out["messages"][-1].content)
        called = [
            c["name"]
            for m in out["messages"]
            for c in (getattr(m, "tool_calls", None) or [])
        ]
        error = None
    except Exception as e:
        answer, called, error = "", [], type(e).__name__
    seconds = round(time.time() - start, 1)

    checks = {}
    if q.get("tools_any"):
        checks["tools_any"] = any(t in called for t in q["tools_any"])
    if q.get("tools_all"):
        checks["tools_all"] = all(t in called for t in q["tools_all"])
    for i, pattern in enumerate(q.get("answer_regex", [])):
        checks[f"answer_{i}"] = re.search(pattern, answer, re.I) is not None
    if q.get("forbidden_tools"):
        checks["no_forbidden_tool"] = not any(t in called for t in q["forbidden_tools"])

    passed = error is None and all(checks.values())
    failed = [k for k, v in checks.items() if not v]
    print(q["id"], "PASS" if passed else "FAIL", f"{seconds}s", called, failed or "", error or "", flush=True)

    results.append(
        {
            **q,
            "answer": answer,
            "tools_called": called,
            "checks": checks,
            "error": error,
            "seconds": seconds,
            "passed": passed,
        }
    )
    time.sleep(4)

out_file = EVAL_DIR / f"results_{questions_file.stem}.json"
out_file.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

total = len(results)
passed_count = sum(r["passed"] for r in results)
print(f"\nPASSED {passed_count}/{total} ({100 * passed_count / total:.0f}%)")
print("Average seconds per question:", round(sum(r["seconds"] for r in results) / total, 1))
print("Failed:", [r["id"] for r in results if not r["passed"]])
flush()
import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(
    base_url="https://integrate.api.nvidia.com/v1",
    api_key=os.getenv("NVIDIA_API_KEY"),
    timeout=60,
)

WANTED = ("nemotron-3.5-lightning",)

tools = [
    {
        "type": "function",
        "function": {
            "name": "check_stock",
            "description": "Get the available quantity of a product by its id.",
            "parameters": {
                "type": "object",
                "properties": {"product_id": {"type": "integer"}},
                "required": ["product_id"],
            },
        },
    }
]

all_ids = sorted(m.id for m in client.models.list().data)
models = [m for m in all_ids if any(w in m for w in WANTED)]
print("found:", models, flush=True)

for model in models:
    start = time.time()
    try:
        reply = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": "How many units of product 5 are available?"}
            ],
            tools=tools,
            tool_choice="auto",
            max_tokens=100,
        )
        calls = reply.choices[0].message.tool_calls
        result = "TOOL CALL OK" if calls else "answered without a tool call"
        print(model, "->", result, f"({time.time() - start:.1f}s)", flush=True)
    except Exception as e:
        print(model, "-> FAILED:", str(e)[:80], flush=True)
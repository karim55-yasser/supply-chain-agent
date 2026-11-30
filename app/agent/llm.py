from openai import OpenAI

from app.core.config import settings

client = OpenAI(
    base_url=settings.llm_base_url,
    api_key=settings.nvidia_api_key,
    timeout=60,
)


def ask_llm(question: str) -> str:
    reply = client.chat.completions.create(
        model=settings.llm_model,
        messages=[{"role": "user", "content": question}],
        max_tokens=300,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    return reply.choices[0].message.content or ""
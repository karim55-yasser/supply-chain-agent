import os

from dotenv import load_dotenv

load_dotenv()


def tracing_enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def get_callbacks():
    """Langfuse callbacks, or an empty list when tracing is not configured."""
    if not tracing_enabled():
        return []
    from langfuse.langchain import CallbackHandler

    return [CallbackHandler()]


def flush():
    """Send pending traces before a short script exits."""
    if tracing_enabled():
        from langfuse import get_client

        get_client().flush()
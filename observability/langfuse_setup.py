"""
observability/langfuse_setup.py — Langfuse callback handler
Wraps every LangChain/LangGraph LLM call in a Langfuse trace with spans.
Set LANGFUSE_ENABLED=false in .env to run without Langfuse.
"""
from __future__ import annotations
import uuid
import config


def get_langfuse_handler(session_id: str | None = None):
    """
    Return a Langfuse CallbackHandler for a given session.
    Returns None if LANGFUSE_ENABLED is false or keys are missing.
    """
    if not config.LANGFUSE_ENABLED:
        return None

    if not config.LANGFUSE_PUBLIC_KEY or not config.LANGFUSE_SECRET_KEY:
        # Warn but don't crash — observability is optional
        print("[Langfuse] WARNING: keys not set, observability disabled.")
        return None

    try:
        from langfuse.callback import CallbackHandler
        return CallbackHandler(
            public_key=config.LANGFUSE_PUBLIC_KEY,
            secret_key=config.LANGFUSE_SECRET_KEY,
            host=config.LANGFUSE_HOST,
            session_id=session_id or str(uuid.uuid4()),
            trace_name="network-design-agent",
        )
    except ImportError:
        print("[Langfuse] langfuse package not installed, skipping.")
        return None
    except Exception as e:
        print(f"[Langfuse] Failed to initialize: {e}")
        return None


def make_run_config(session_id: str, extra_callbacks: list | None = None) -> dict:
    """
    Build the LangChain run config dict with Langfuse callback attached.
    Pass this as `config=make_run_config(...)` to .invoke() calls.
    """
    callbacks = extra_callbacks or []
    handler = get_langfuse_handler(session_id)
    if handler:
        callbacks.append(handler)
    return {"callbacks": callbacks}

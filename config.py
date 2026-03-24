"""
config.py — Centralized configuration for Network Design Agent
All settings are loaded from environment variables (.env file).
"""
from dotenv import load_dotenv
import os

load_dotenv()

# Ensure localhost connections bypass any system proxy —
# affects ChatOllama's internal httpx client and all httpx usage.
no_proxy = os.environ.get("NO_PROXY", "")
if "127.0.0.1" not in no_proxy:
    os.environ["NO_PROXY"] = f"127.0.0.1,localhost,{no_proxy}".rstrip(",")

# ─── LLM ───────────────────────────────────────────────────
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama")
LLM_MODEL: str = os.getenv("LLM_MODEL", "qwen3:8b")
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").replace("localhost", "127.0.0.1")
OLLAMA_NUM_CTX: int = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
OLLAMA_KEEP_ALIVE: str = os.getenv("OLLAMA_KEEP_ALIVE", "30m")
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
AZURE_OPENAI_API_KEY: str = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_OPENAI_ENDPOINT: str = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")

# ─── EVE-NG ────────────────────────────────────────────────
EVENG_HOST: str = os.getenv("EVENG_HOST", "http://192.168.1.10")
EVENG_USER: str = os.getenv("EVENG_USER", "admin")
EVENG_PASS: str = os.getenv("EVENG_PASS", "eve")

# ─── Langfuse ──────────────────────────────────────────────
LANGFUSE_PUBLIC_KEY: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY: str = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST: str = os.getenv("LANGFUSE_HOST", "http://localhost:3000")
LANGFUSE_ENABLED: bool = os.getenv("LANGFUSE_ENABLED", "true").lower() == "true"

# ─── Agent ─────────────────────────────────────────────────
MAX_FIX_RETRIES: int = int(os.getenv("MAX_FIX_RETRIES", "3"))
NODE_START_TIMEOUT: int = int(os.getenv("NODE_START_TIMEOUT", "120"))

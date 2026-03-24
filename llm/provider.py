"""
llm/provider.py — LLM Provider factory
Supports: ollama (default), openai, deepseek, azure
Switch provider by setting LLM_PROVIDER in .env
"""
from langchain_core.language_models import BaseChatModel
import config


def get_llm(temperature: float = 0.1) -> BaseChatModel:
    """Return a LangChain chat model based on the configured provider."""
    provider = config.LLM_PROVIDER.lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=config.LLM_MODEL,
            base_url=config.OLLAMA_BASE_URL,
            temperature=temperature,
            num_ctx=config.OLLAMA_NUM_CTX,
            keep_alive=config.OLLAMA_KEEP_ALIVE,
            streaming=True,
            # Ensure JSON output works reliably
            format="",
        )

    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=config.LLM_MODEL,
            api_key=config.OPENAI_API_KEY,
            temperature=temperature,
        )

    elif provider == "deepseek":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=config.LLM_MODEL,
            api_key=config.DEEPSEEK_API_KEY,
            base_url="https://api.deepseek.com/v1",
            temperature=temperature,
        )

    elif provider == "azure":
        from langchain_openai import AzureChatOpenAI
        return AzureChatOpenAI(
            azure_deployment=config.LLM_MODEL,
            api_key=config.AZURE_OPENAI_API_KEY,
            azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
            api_version=config.AZURE_OPENAI_API_VERSION,
            temperature=temperature,
        )

    else:
        raise ValueError(
            f"Unknown LLM_PROVIDER='{provider}'. "
            "Supported: ollama, openai, deepseek, azure"
        )

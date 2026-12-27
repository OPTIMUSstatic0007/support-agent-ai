from app.core.config import Settings
from app.llm.base import LLM


def get_llm(config: Settings) -> LLM:
    if config.llm_provider == "gemini":
        from app.llm.gemini import GeminiLLM

        return GeminiLLM(config.google_api_key, config.gemini_model, config.gemini_embed_model)
    if config.llm_provider == "ollama":
        from app.llm.ollama import OllamaLLM

        return OllamaLLM(
            config.ollama_url, config.ollama_model, config.ollama_embed_model, config.llm_timeout_seconds
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {config.llm_provider}")

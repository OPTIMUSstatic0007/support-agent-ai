from google import genai
from google.genai import types

from app.llm.base import ModelUnavailable, parse_reply


class GeminiLLM:
    def __init__(self, api_key: str, model: str, embed_model: str, client=None):
        if client is None and not (api_key and model):
            raise ModelUnavailable("Set GOOGLE_API_KEY and GEMINI_MODEL to use Gemini")
        self.name = model
        self.embed_name = embed_model
        self._client = client or genai.Client(api_key=api_key)

    def chat_json(self, system: str, messages: list[dict], schema: dict) -> dict:
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part(text=m["content"])],
            )
            for m in messages
        ]
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0,
            response_mime_type="application/json",
            response_json_schema=schema,
        )
        error: Exception | None = None
        for _ in range(2):
            try:
                reply = self._client.models.generate_content(model=self.name, contents=contents, config=config)
            except Exception as exc:  # the SDK raises several unrelated types
                raise ModelUnavailable(f"Gemini: {type(exc).__name__}") from exc
            try:
                return parse_reply(reply.text or "", schema)
            except ValueError as exc:
                error = exc
        raise ModelUnavailable(f"Gemini gave an unusable reply: {error}")

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            reply = self._client.models.embed_content(model=self.embed_name, contents=texts)
        except Exception as exc:
            raise ModelUnavailable(f"Gemini: {type(exc).__name__}") from exc
        return [e.values for e in reply.embeddings]

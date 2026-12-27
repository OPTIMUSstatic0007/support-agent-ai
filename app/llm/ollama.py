import httpx

from app.llm.base import ModelUnavailable, parse_reply


class OllamaLLM:
    def __init__(self, url: str, model: str, embed_model: str, timeout: float = 90, transport=None):
        self.name = model
        self.embed_name = embed_model
        self._http = httpx.Client(base_url=url, timeout=httpx.Timeout(timeout, connect=5), transport=transport)

    def _post(self, path: str, body: dict) -> dict:
        try:
            response = self._http.post(path, json=body)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelUnavailable(f"Ollama: {exc}") from exc

    def chat_json(self, system: str, messages: list[dict], schema: dict) -> dict:
        body = {
            "model": self.name,
            "messages": [{"role": "system", "content": system}, *messages],
            "format": schema,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 600},
        }
        error: Exception | None = None
        for _ in range(2):
            reply = self._post("/api/chat", body)
            try:
                return parse_reply(reply["message"]["content"], schema)
            except (KeyError, TypeError, ValueError) as exc:
                error = exc
        raise ModelUnavailable(f"Ollama gave an unusable reply: {error}")

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        reply = self._post("/api/embed", {
            "model": self.embed_name,
            "input": texts,
            "keep_alive": "30m",
            # On the processor: on an 8 GB card it would push the chat model out, and reloading that takes 20 seconds.
            "options": {"num_gpu": 0},
        })
        vectors = reply.get("embeddings") or []
        if len(vectors) != len(texts):
            raise ModelUnavailable("Ollama returned the wrong number of embeddings")
        return vectors

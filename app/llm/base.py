import json
from typing import Protocol


class ModelUnavailable(RuntimeError):
    """The AI model can't be reached or didn't give a usable reply."""


class LLM(Protocol):
    name: str
    embed_name: str

    def chat_json(self, system: str, messages: list[dict], schema: dict) -> dict: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def parse_reply(raw: str, schema: dict) -> dict:
    """Parse a JSON reply and check the required fields. Raises ValueError when it isn't usable."""
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("reply is not an object")
    missing = [key for key in schema.get("required", []) if key not in value]
    if missing:
        raise ValueError(f"reply is missing {missing}")
    return value

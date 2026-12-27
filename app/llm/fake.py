"""A stand-in model for tests. It never touches the network."""

import re
import zlib

from app.llm.base import ModelUnavailable


class FakeLLM:
    name = "fake"
    embed_name = "fake-embed"

    def __init__(self, *replies: dict | Exception):
        self.replies = list(replies)
        self.chats: list[dict] = []
        self.embedded: list[str] = []

    def chat_json(self, system: str, messages: list[dict], schema: dict) -> dict:
        self.chats.append({"system": system, "messages": messages})
        if not self.replies:
            raise ModelUnavailable("no reply prepared")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Word-count vectors, so texts sharing words are close to each other."""
        self.embedded.extend(texts)
        vectors = []
        for text in texts:
            vector = [0.0] * 512
            for word in re.findall(r"\w+", text.lower()):
                vector[zlib.crc32(word.encode()) % 512] += 1.0
            vectors.append(vector if any(vector) else [1.0] + [0.0] * 511)
        return vectors

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.db.models import Message
from app.runtime import Runtime

router = APIRouter(prefix="/api", tags=["Chat"])


class ChatMessage(BaseModel):
    conversation_id: str = Field(max_length=36)
    text: str


def runtime(request: Request) -> Runtime:
    return request.app.state.runtime


def message_view(m: Message) -> dict:
    shown = ("route", "sources", "cards", "buttons", "language")
    return {"id": m.id, "role": m.role, "text": m.text, "at": m.created_at.isoformat(),
            **{k: m.meta[k] for k in shown if k in m.meta}}


@router.get("/pack")
def current_pack(request: Request) -> dict:
    pack = runtime(request).active
    if pack is None:
        raise HTTPException(503, "No business is set up yet.")
    return {
        "id": pack.id, "name": pack.name, "tagline": pack.tagline, "kind": pack.kind, "colours": pack.colours.model_dump(),
        "greeting": pack.greeting, "suggestions": pack.suggestions, "demo_label": pack.demo_label,
        "contact": pack.contact, "hours": pack.hours, "about": pack.about,
        "highlights": [
            {"name": i["name"], "note": i.get("note", "")} for i in pack.records("catalog") if i.get("popular")
        ][:6],
        "max_message_chars": runtime(request).config.max_message_chars,
    }


@router.post("/chat/start")
def start(request: Request) -> dict:
    rt = runtime(request)
    if not request.app.state.start_limit.allow(request.client.host if request.client else "?"):
        raise HTTPException(429, "Too many new chats. Please wait a minute.")
    if rt.active is None:
        raise HTTPException(503, "No business is set up yet.")
    return {"conversation_id": rt.store.start_conversation(rt.active.id).id}


@router.post("/chat")
def chat(message: ChatMessage, request: Request) -> dict:
    rt = runtime(request)
    text = message.text.strip()
    if not text:
        raise HTTPException(422, "Please type a message.")
    if len(text) > rt.config.max_message_chars:
        raise HTTPException(413, f"Please keep it under {rt.config.max_message_chars} characters.")
    conversation = rt.store.conversation(message.conversation_id)
    if conversation is None or conversation.ended or conversation.pack_id not in rt.packs:
        raise HTTPException(410, "This chat has ended. Please start a new one.")
    client = request.client.host if request.client else "?"
    if not request.app.state.chat_limit.allow(client):
        raise HTTPException(429, "You're sending messages very quickly. Please wait a minute.")
    if rt.store.messages_today() >= rt.config.daily_message_limit:
        raise HTTPException(429, "The chat has reached its limit for today. Please call us instead.")
    lock = request.app.state.chat_locks.setdefault(conversation.id, request.app.state.new_lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Still answering your last message.")
    try:
        rt.agent(conversation.pack_id).reply(conversation.id, text)
    finally:
        lock.release()
    return {"messages": [message_view(m) for m in rt.store.messages(conversation.id, limit=2)]}


@router.get("/chat/{conversation_id}/messages")
def messages(conversation_id: str, request: Request, after: int = 0) -> dict:
    """New messages, such as a confirmation from the owner page."""
    rt = runtime(request)
    conversation = rt.store.conversation(conversation_id)
    if conversation is None:
        raise HTTPException(404, "No such chat.")
    return {"ended": conversation.ended, "messages": [message_view(m) for m in rt.store.messages(conversation_id, after)]}

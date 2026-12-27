import io
import json
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from app.api.routes.chat import message_view, runtime
from app.core.config import ROOT
from app.db.models import Ticket
from app.llm.base import ModelUnavailable
from app.packs import Pack
from app.replies import say

COOKIE = "owner_session"
MAX_UPLOAD = 5 * 1024 * 1024
NOT_READY = "The AI model isn't running. Start Ollama and try again."


def signed_in(request: Request) -> None:
    if request.cookies.get(COOKIE) not in request.app.state.owner_sessions:
        raise HTTPException(401, "Please sign in.")


open_router = APIRouter(prefix="/api/owner", tags=["Owner"])
router = APIRouter(prefix="/api/owner", tags=["Owner"], dependencies=[Depends(signed_in)])


class Login(BaseModel):
    password: str = Field(max_length=200)


class TicketUpdate(BaseModel):
    status: str
    note: str = Field(default="", max_length=1000)


class PersonReply(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@open_router.post("/login")
def login(body: Login, request: Request, response: Response) -> dict:
    password = runtime(request).config.owner_password
    if not password:
        raise HTTPException(503, "Set OWNER_PASSWORD in the .env file first, then restart.")
    if not request.app.state.login_limit.allow(request.client.host if request.client else "?"):
        raise HTTPException(429, "Too many tries. Please wait a minute.")
    if not secrets.compare_digest(body.password.encode(), password.encode()):
        raise HTTPException(401, "That password isn't right.")
    token = secrets.token_urlsafe(32)
    request.app.state.owner_sessions.add(token)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=12 * 3600)
    return {"ok": True}


@open_router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    request.app.state.owner_sessions.discard(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE)
    return {"ok": True}


def known_pack(pack_id: str, request: Request) -> Pack:
    pack = runtime(request).packs.get(pack_id)
    if pack is None:
        raise HTTPException(404, "No such business.")
    return pack


def score(pack: Pack, request: Request) -> dict | None:
    folder = runtime(request).config.data_dir / "evals" if pack.private else ROOT / "evals" / "results"
    path: Path = folder / f"{pack.id}.json"
    return json.loads(path.read_text(encoding="utf-8"))["summary"] if path.is_file() else None


def ticket_view(t: Ticket) -> dict:
    return {"id": t.id, "kind": t.kind, "status": t.status, "name": t.name, "phone": t.phone, "data": t.data,
            "note": t.note, "at": t.created_at.isoformat(), "conversation_id": t.conversation_id}


@router.get("/packs")
def packs(request: Request) -> dict:
    rt = runtime(request)
    active = rt.active
    return {
        "active": active.id if active else None,
        "model": rt.llm.name,
        "packs": [
            {"id": p.id, "name": p.name, "kind": p.kind, "private": p.private, "colours": p.colours.model_dump(),
             "score": score(p, request)}
            for p in rt.packs.values()
        ],
    }


@router.post("/packs/{pack_id}/activate")
def activate(pack: Pack = Depends(known_pack), *, request: Request) -> dict:
    try:
        runtime(request).switch(pack.id)
    except ModelUnavailable as exc:
        raise HTTPException(503, NOT_READY) from exc
    return {"active": pack.id}


@router.post("/packs/{pack_id}/reset")
def reset(pack: Pack = Depends(known_pack), *, request: Request) -> dict:
    runtime(request).store.reset(pack.id)
    return {"ok": True}


@router.get("/packs/{pack_id}/conversations")
def conversations(pack: Pack = Depends(known_pack), *, request: Request) -> list[dict]:
    return runtime(request).store.conversations(pack.id)


@router.get("/packs/{pack_id}/tickets")
def tickets(pack: Pack = Depends(known_pack), *, request: Request) -> list[dict]:
    return [ticket_view(t) for t in runtime(request).store.tickets(pack.id)]


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, request: Request) -> list[dict]:
    return [message_view(m) for m in runtime(request).store.messages(conversation_id)]


@router.post("/conversations/{conversation_id}/reply")
def reply(conversation_id: str, body: PersonReply, request: Request) -> dict:
    store = runtime(request).store
    if store.conversation(conversation_id) is None:
        raise HTTPException(404, "No such chat.")
    return message_view(store.add_message(conversation_id, "person", body.text.strip()))


@router.post("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketUpdate, request: Request) -> dict:
    store = runtime(request).store
    before = store.ticket(ticket_id)
    if before is None:
        raise HTTPException(404, "No such ticket.")
    try:
        ticket = store.update_ticket(ticket_id, body.status, body.note)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    chat = store.conversation(ticket.conversation_id)
    if chat and ticket.status != before.status and ticket.status in ("accepted", "declined"):
        store.add_message(chat.id, "person", say(f"{ticket.status}_{ticket.kind}", chat.language, **ticket.data))
    return ticket_view(ticket)


@router.get("/packs/{pack_id}/documents")
def documents(pack: Pack = Depends(known_pack), *, request: Request) -> dict:
    uploads = runtime(request).uploads(pack.id)
    return {
        "built_in": [{"title": d.title, "filename": d.filename} for d in pack.documents],
        "uploaded": [{"title": d.title, "filename": d.filename} for d in uploads],
    }


def read_upload(name: str, content: bytes) -> str:
    kind = Path(name).suffix.lower()
    if kind == ".pdf":
        from pypdf import PdfReader

        try:
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)
        except Exception as exc:
            raise HTTPException(422, "That PDF can't be opened.") from exc
    elif kind in (".md", ".txt"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(422, "Please save the file as UTF-8 text.") from exc
    else:
        raise HTTPException(415, "Please upload a PDF, .txt or .md file.")
    if len(text.strip()) < 20:
        raise HTTPException(422, "There is no readable text in that file. Scanned pages don't work yet.")
    return text.strip()


@router.post("/packs/{pack_id}/documents")
def upload(file: UploadFile, pack: Pack = Depends(known_pack), *, request: Request) -> dict:
    content = file.file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, "Please keep files under 5 MB.")
    text = read_upload(file.filename or "", content)
    try:
        doc = runtime(request).add_upload(pack.id, file.filename or "document", text)
    except ModelUnavailable as exc:
        raise HTTPException(503, NOT_READY) from exc
    return {"title": doc.title, "filename": doc.filename}


@router.delete("/packs/{pack_id}/documents/{filename}")
def remove(filename: str, pack: Pack = Depends(known_pack), *, request: Request) -> dict:
    if not runtime(request).delete_upload(pack.id, filename):
        raise HTTPException(404, "No such document.")
    return {"ok": True}

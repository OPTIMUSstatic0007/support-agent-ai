import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, delete, func, select, update
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, Conversation, Message, Setting, Ticket

# What a ticket starts as, and what a person can change it to.
STATUSES = {
    "question": ("open", {"open", "closed"}),
    "appointment": ("requested", {"requested", "accepted", "declined"}),
    "return": ("requested", {"requested", "accepted", "declined"}),
    "enquiry": ("open", {"open", "closed"}),
}


class Store:
    def __init__(self, path: Path | str, now: Callable[[], datetime] = datetime.now):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        kwargs = {"connect_args": {"check_same_thread": False}}
        if path == ":memory:":
            from sqlalchemy.pool import StaticPool

            kwargs["poolclass"] = StaticPool
        self._engine = create_engine(f"sqlite:///{path}", **kwargs)
        Base.metadata.create_all(self._engine)
        self._session = sessionmaker(self._engine, expire_on_commit=False)
        self.now = now

    # Active pack
    def active_pack(self) -> str | None:
        with self._session() as s:
            row = s.get(Setting, "active_pack")
            return row.value if row else None

    def set_active_pack(self, pack_id: str) -> None:
        """Switch business. Every open chat ends, so none can carry on under the new business."""
        with self._session.begin() as s:
            s.merge(Setting(key="active_pack", value=pack_id))
            s.execute(update(Conversation).values(ended=True, flow=None))

    # Chats
    def start_conversation(self, pack_id: str) -> Conversation:
        with self._session.begin() as s:
            row = Conversation(id=str(uuid.uuid4()), pack_id=pack_id, created_at=self.now(), language="en", ended=False)
            s.add(row)
            return row

    def conversation(self, conversation_id: str) -> Conversation | None:
        with self._session() as s:
            return s.get(Conversation, conversation_id)

    def update_conversation(self, conversation_id: str, **values) -> None:
        with self._session.begin() as s:
            s.execute(update(Conversation).where(Conversation.id == conversation_id).values(**values))

    def add_message(self, conversation_id: str, role: str, text: str, **meta) -> Message:
        with self._session.begin() as s:
            row = Message(conversation_id=conversation_id, role=role, text=text, meta=meta, created_at=self.now())
            s.add(row)
            s.flush()
            return row

    def messages(self, conversation_id: str, after: int = 0, limit: int | None = None) -> list[Message]:
        """Oldest first. With `limit`, only the most recent ones."""
        with self._session() as s:
            query = (
                select(Message)
                .where(Message.conversation_id == conversation_id, Message.id > after)
                .order_by(Message.id.desc())
            )
            return list(s.scalars(query.limit(limit) if limit else query))[::-1]

    def conversations(self, pack_id: str, limit: int = 50) -> list[dict]:
        with self._session() as s:
            rows = s.scalars(
                select(Conversation).where(Conversation.pack_id == pack_id).order_by(Conversation.created_at.desc())
            )
            out = []
            for row in rows:
                first = s.scalar(
                    select(Message.text)
                    .where(Message.conversation_id == row.id, Message.role == "user")
                    .order_by(Message.id)
                    .limit(1)
                )
                if first is None:
                    continue
                count = s.scalar(select(func.count(Message.id)).where(Message.conversation_id == row.id))
                out.append(
                    {"id": row.id, "first": first, "messages": count, "created_at": row.created_at, "ended": row.ended}
                )
                if len(out) == limit:
                    break
            return out

    def messages_today(self) -> int:
        start = self.now().replace(hour=0, minute=0, second=0, microsecond=0)
        with self._session() as s:
            return s.scalar(
                select(func.count(Message.id)).where(Message.role == "user", Message.created_at >= start)
            )

    # Tickets
    def create_ticket(self, pack_id: str, conversation_id: str, kind: str, name="", phone="", data=None) -> Ticket:
        with self._session.begin() as s:
            row = Ticket(
                pack_id=pack_id, conversation_id=conversation_id, kind=kind, status=STATUSES[kind][0],
                name=name, phone=phone, data=data or {}, note="", created_at=self.now(),
            )
            s.add(row)
            s.flush()
            return row

    def tickets(self, pack_id: str, kind: str | None = None) -> list[Ticket]:
        with self._session() as s:
            query = select(Ticket).where(Ticket.pack_id == pack_id).order_by(Ticket.id.desc())
            return list(s.scalars(query.where(Ticket.kind == kind) if kind else query))

    def ticket(self, ticket_id: int) -> Ticket | None:
        with self._session() as s:
            return s.get(Ticket, ticket_id)

    def update_ticket(self, ticket_id: int, status: str, note: str = "") -> Ticket:
        with self._session.begin() as s:
            row = s.get(Ticket, ticket_id)
            if row is None:
                raise KeyError(ticket_id)
            if status not in STATUSES[row.kind][1]:
                raise ValueError(f"{row.kind} can't be {status}")
            row.status = status
            row.note = note or row.note
            return row

    def reset(self, pack_id: str) -> None:
        """Delete the chats and tickets of one pack."""
        with self._session.begin() as s:
            ids = select(Conversation.id).where(Conversation.pack_id == pack_id).scalar_subquery()
            s.execute(delete(Message).where(Message.conversation_id.in_(ids)).execution_options(synchronize_session=False))
            s.execute(delete(Ticket).where(Ticket.pack_id == pack_id))
            s.execute(delete(Conversation).where(Conversation.pack_id == pack_id))

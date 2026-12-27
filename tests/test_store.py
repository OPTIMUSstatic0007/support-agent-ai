from datetime import datetime

import pytest

from app.db.store import Store


def test_reset_clears_only_one_pack():
    store = Store(":memory:")
    a, b = store.start_conversation("a"), store.start_conversation("b")
    for c in (a, b):
        store.add_message(c.id, "user", "hello")
        store.create_ticket(c.pack_id, c.id, "question", "Asha", "9876543210", {"question": "?"})
    store.reset("a")
    assert store.conversations("a") == [] and store.tickets("a") == [] and store.messages(a.id) == []
    assert len(store.conversations("b")) == len(store.tickets("b")) == len(store.messages(b.id)) == 1


def test_switching_pack_ends_open_chats():
    store = Store(":memory:")
    chat = store.start_conversation("a")
    store.update_conversation(chat.id, flow={"type": "ticket", "data": {}})
    store.set_active_pack("b")
    assert store.active_pack() == "b"
    assert store.conversation(chat.id).ended and store.conversation(chat.id).flow is None


def test_requests_start_unconfirmed_and_reject_unknown_status():
    store = Store(":memory:")
    ticket = store.create_ticket("a", "c", "appointment")
    assert ticket.status == "requested"
    assert store.update_ticket(ticket.id, "accepted").status == "accepted"
    with pytest.raises(ValueError):
        store.update_ticket(ticket.id, "closed")
    with pytest.raises(KeyError):
        store.update_ticket(99, "accepted")


def test_messages_today_and_recent_messages():
    clock = [datetime(2026, 12, 27, 23, 59)]
    store = Store(":memory:", now=lambda: clock[0])
    chat = store.start_conversation("a")
    store.add_message(chat.id, "user", "one")
    clock[0] = datetime(2026, 12, 28, 0, 1)
    store.add_message(chat.id, "user", "two")
    store.add_message(chat.id, "assistant", "three")
    assert store.messages_today() == 1
    assert [m.text for m in store.messages(chat.id, limit=2)] == ["two", "three"]

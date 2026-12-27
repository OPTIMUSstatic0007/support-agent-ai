import pytest
from fastapi.testclient import TestClient

from app.api.limits import RateLimit
from app.core.config import Settings
from app.db.store import Store
from app.llm.fake import FakeLLM
from app.main import create_app
from app.runtime import Runtime
from tests.helpers import make_pack
from tests.test_agent import answer, plan
from tests.test_actions import SHOP


@pytest.fixture
def setup(tmp_path):
    def build(*replies, **config):
        values = dict(data_dir=tmp_path / "data", packs_dir=tmp_path / "none", private_packs_dir=tmp_path / "none",
                      owner_password="letmein", default_pack="test-clinic", min_similarity=0.1)
        cfg = Settings(_env_file=None, **{**values, **config})
        rt = Runtime(cfg, llm=FakeLLM(*replies), store=Store(":memory:"))
        rt.packs = {"test-clinic": make_pack(), "shop": make_pack(**SHOP, name="Shop")}
        return TestClient(create_app(cfg, rt)), rt

    return build


def start(client):
    return client.post("/api/chat/start").json()["conversation_id"]


def send(client, chat, text):
    return client.post("/api/chat", json={"conversation_id": chat, "text": text})


def sign_in(client):
    assert client.post("/api/owner/login", json={"password": "letmein"}).status_code == 200


def test_chat_answers(setup):
    client, _ = setup(plan(), answer("Open 10 am to 8 pm."))
    messages = send(client, start(client), "timings?").json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["sources"] == ["Timings"]


@pytest.mark.parametrize("text,status", [("   ", 422), ("x" * 1001, 413)])
def test_bad_messages(setup, text, status):
    client, _ = setup()
    assert send(client, start(client), text).status_code == status


def test_unknown_chat(setup):
    client, _ = setup()
    assert send(client, "nope", "hi").status_code == 410


def test_owner_routes_need_the_password(setup):
    client, _ = setup()
    for path in ("packs", "packs/shop/tickets", "packs/shop/conversations", "conversations/x", "packs/shop/documents"):
        assert client.get(f"/api/owner/{path}").status_code == 401
    for path in ("packs/shop/activate", "packs/shop/reset", "tickets/1", "packs/shop/documents"):
        assert client.post(f"/api/owner/{path}").status_code == 401
    assert client.post("/api/owner/login", json={"password": "wrong"}).status_code == 401
    sign_in(client)
    assert client.get("/api/owner/packs").json()["active"] == "test-clinic"


def test_owner_page_is_closed_without_a_password(setup):
    client, _ = setup(owner_password="")
    assert client.post("/api/owner/login", json={"password": ""}).status_code == 503


def test_password_guessing_is_slowed(setup):
    client, _ = setup()
    codes = [client.post("/api/owner/login", json={"password": str(i)}).status_code for i in range(7)]
    assert codes[-1] == 429


def test_switching_ends_old_chats(setup):
    client, _ = setup()
    chat = start(client)
    sign_in(client)
    assert client.post("/api/owner/packs/shop/activate").status_code == 200
    assert send(client, chat, "hi").status_code == 410
    assert client.get("/api/pack").json()["name"] == "Shop"
    assert client.post("/api/owner/packs/none/activate").status_code == 404


def test_limits(setup):
    client, _ = setup(messages_per_minute=2)
    chat = start(client)
    assert [send(client, chat, "hi").status_code for _ in range(3)] == [200, 200, 429]
    client, _ = setup(daily_message_limit=1)
    chat = start(client)
    assert [send(client, chat, "hi").status_code for _ in range(2)] == [200, 429]


def test_rate_limit_window():
    now = [0.0]
    limit = RateLimit(1, 60, clock=lambda: now[0])
    assert limit.allow("a") and not limit.allow("a") and limit.allow("b")
    now[0] = 60
    assert limit.allow("a")


def test_upload_becomes_searchable_and_can_be_removed(setup):
    client, rt = setup()
    sign_in(client)
    url = "/api/owner/packs/test-clinic/documents"
    files = {"file": ("../../Festival offer.txt", b"Diwali discount is 10 percent on whitening.", "text/plain")}
    assert client.post(url, files=files).json() == {"title": "Festival offer", "filename": "festival-offer.md"}
    index = rt.agent("test-clinic").index
    assert index.search("diwali discount")[0].chunk.title == "Festival offer"
    assert rt.agent("shop").index.search("diwali discount")[0].chunk.title != "Festival offer"
    assert client.delete(f"{url}/festival-offer.md").status_code == 200
    assert all(h.chunk.title != "Festival offer" for h in index.search("diwali discount"))
    assert client.delete(f"{url}/festival-offer.md").status_code == 404


@pytest.mark.parametrize("name,content,status", [
    ("a.exe", b"x" * 50, 415), ("a.txt", b"short", 422), ("a.pdf", b"not a pdf at all, really", 422),
    ("a.txt", "नमस्ते".encode("utf-16"), 422), ("a.txt", b"x" * (5 * 1024 * 1024 + 1), 413),
])
def test_bad_uploads(setup, name, content, status):
    client, _ = setup()
    sign_in(client)
    assert client.post("/api/owner/packs/shop/documents", files={"file": (name, content)}).status_code == status


def test_accepting_a_booking_tells_the_customer(setup):
    client, rt = setup()
    chat = start(client)
    ticket = rt.store.create_ticket("test-clinic", chat, "appointment", "A", "9876543210",
                                    {"service": "Cleaning", "slot": "Mon 28 Dec, 10:00 am"})
    sign_in(client)
    assert client.post(f"/api/owner/tickets/{ticket.id}", json={"status": "closed"}).status_code == 422
    for _ in range(2):
        assert client.post(f"/api/owner/tickets/{ticket.id}", json={"status": "accepted"}).status_code == 200
    messages = client.get(f"/api/chat/{chat}/messages").json()["messages"]
    assert [(m["role"], "confirmed" in m["text"]) for m in messages] == [("person", True)]

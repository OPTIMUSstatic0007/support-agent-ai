from datetime import datetime

import pytest

from app.agent.graph import Agent
from app.db.store import Store
from app.llm.base import ModelUnavailable
from app.llm.fake import FakeLLM
from app.rag.index import PackIndex
from tests.helpers import make_pack
from tests.test_actions import SHOP


def plan(route="documents", action="none", item="", question="opening hours", **more):
    return {"route": action if route == "action" else route, "item": item, "question": question, "jain": False, "vegan": False,
            "max_price": 0, **more}


def answer(text, sources=(1,), answered=True):
    return {"answered": answered, "answer": text, "sources": list(sources)}


@pytest.fixture
def make(tmp_path):
    def build(*replies, **pack_changes):
        llm = FakeLLM(*replies)
        store = Store(":memory:", now=lambda: datetime(2026, 12, 28, 9, 0))
        pack = make_pack(**pack_changes)
        index = PackIndex(pack, FakeLLM(), tmp_path)
        index.build()
        agent = Agent(pack, llm, index, store, min_similarity=0.1)
        chat = store.start_conversation(pack.id).id
        return agent, llm, store, chat

    return build


def test_answer_from_documents_names_its_source(make):
    agent, llm, store, chat = make(plan(), answer("We are open Monday to Saturday, 10 am to 8 pm."))
    reply = agent.reply(chat, "When are you open?")
    assert (reply.route, reply.sources) == ("documents", ["Timings"])
    assert "Closed on Sundays" in llm.chats[1]["system"]
    assert [m.role for m in store.messages(chat)] == ["user", "assistant"]


def test_not_covered_offers_the_team_and_yes_opens_a_ticket(make):
    agent, _, store, chat = make(plan(question="braces"), answer("", answered=False))
    reply = agent.reply(chat, "Do you do braces?")
    assert reply.route == "not_covered" and reply.offer == "team"
    assert "name" in agent.reply(chat, "yes please").text
    agent.reply(chat, "Asha")
    assert "passed your question" in agent.reply(chat, "98765 43210").text
    assert store.tickets("test-clinic")[0].data["question"] == "Do you do braces?"


@pytest.mark.parametrize("text", ["my chest pain is bad", "saans nahi aa rahi"])
def test_emergency_never_calls_the_model(make, text):
    agent, llm, _, chat = make()
    reply = agent.reply(chat, text)
    assert "112" in reply.text and llm.chats == []


def test_emergency_in_the_middle_of_a_booking(make):
    agent, _, store, chat = make(plan("action", "book_appointment", "root canal"))
    agent.reply(chat, "book root canal")
    reply = agent.reply(chat, "he is unconscious")
    assert "112" in reply.text and "Which time" not in reply.text
    assert store.conversation(chat).flow is None and reply.buttons == []


def test_router_can_flag_an_emergency_too(make):
    agent, _, _, chat = make(plan("emergency"))
    assert "112" in agent.reply(chat, "something is very wrong with my father").text


def test_medicine_question_is_refused_without_the_model(make):
    agent, llm, _, chat = make()
    reply = agent.reply(chat, "daant mein dard hai, kaunsi painkiller lu?")
    assert reply.route == "medical_advice" and reply.language == "hinglish" and llm.chats == []


def test_answer_that_names_a_medicine_is_replaced(make):
    agent, _, _, chat = make(plan(), answer("Take ibuprofen."))
    assert agent.reply(chat, "my tooth hurts").route == "medical_advice"


def test_price_is_written_from_pack_data(make):
    agent, llm, _, chat = make(plan("action", "search_catalog", "root canal"))
    reply = agent.reply(chat, "root canal ka kitna charge hai")
    assert reply.text == "Root canal treatment: Rs 4,000 to 7,000 per tooth. The crown is not included."
    assert len(llm.chats) == 1


def test_unknown_item_falls_back_to_documents(make):
    agent, _, _, chat = make(plan("action", "search_catalog", "braces", "Do you do braces?"), answer("", answered=False))
    assert agent.reply(chat, "braces price?").route == "not_covered"


def test_invented_number_is_never_shown(make):
    agent, _, _, chat = make(plan(), answer("It costs Rs 999."), answer("It costs Rs 888."))
    reply = agent.reply(chat, "parking cost?")
    assert reply.route == "not_covered" and "999" not in reply.text and "888" not in reply.text


def test_invented_number_can_be_corrected_once(make):
    agent, llm, _, chat = make(plan(), answer("Open till 9 pm."), answer("Open till 8 pm."))
    assert agent.reply(chat, "closing time?").text == "Open till 8 pm."
    assert "used 9" in llm.chats[2]["system"]


@pytest.mark.parametrize("failure", [ModelUnavailable("down"), RuntimeError("bug")])
def test_model_failure_gives_a_polite_reply(make, failure):
    agent, _, _, chat = make(failure)
    reply = agent.reply(chat, "When are you open?")
    assert reply.route == "unavailable" and reply.offer == "team"


def test_question_during_booking_is_answered_then_booking_resumes(make):
    agent, _, store, chat = make(
        plan("action", "book_appointment", "root canal"), plan(question="parking"), answer("Yes, free parking for 6 cars.")
    )
    slot = agent.reply(chat, "I want a root canal appointment").buttons[0]["value"]
    agent.reply(chat, slot)
    reply = agent.reply(chat, "is there parking?")
    assert reply.text.startswith("Yes, free parking for 6 cars.") and "name" in reply.text
    assert agent.reply(chat, "Rohan").text.startswith("And a 10-digit")
    agent.reply(chat, "9876543210")
    assert store.tickets("test-clinic")[0].name == "Rohan"


def test_starting_something_else_replaces_the_booking(make):
    agent, _, store, chat = make(plan("action", "book_appointment", "root canal"), plan("person"))
    agent.reply(chat, "book root canal")
    reply = agent.reply(chat, "can I talk to a human?")
    assert store.conversation(chat).flow["type"] == "ticket" and "time suits" not in reply.text


def test_department_then_yes_starts_a_booking(make):
    agent, _, _, chat = make(plan("action", "find_department", "tooth pain"))
    assert agent.reply(chat, "who should I see for tooth pain?").cards[0]["title"] == "Dr. Asha Test"
    assert agent.reply(chat, "yes").route == "appointment"


def test_shop_does_not_use_clinic_rules(make):
    agent, _, _, chat = make(plan(), answer("Yes."), **SHOP)
    assert agent.reply(chat, "do you sell medicine tablets pouch, which one").route == "documents"


@pytest.mark.parametrize("text,language", [("hi", "en"), ("नमस्ते", "hi"), ("thanks", "en")])
def test_greetings_skip_the_model(make, text, language):
    agent, llm, _, chat = make()
    reply = agent.reply(chat, text)
    assert (reply.route, reply.language, llm.chats) == ("smalltalk", language, [])


def test_unknown_facts_are_named_in_the_prompt(make):
    agent, llm, _, chat = make(plan(), answer("", answered=False), hours=None, contact={"address": None, "phone": "1"})
    agent.reply(chat, "where are you?")
    assert "Not known, so say you don't have it: address, opening hours." in llm.chats[1]["system"]


def test_router_prompt_lists_departments_only_where_the_chat_can_look_them_up():
    from app.agent.prompts import router_prompt

    assert "General dentistry: root canal, cleaning, tooth pain" in router_prompt(make_pack())
    assert "General dentistry" not in router_prompt(make_pack(actions=["search_catalog"]))

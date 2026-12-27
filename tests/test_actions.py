from datetime import date, datetime

import pytest

from app.actions.catalog import find_items, find_staff, item_line, named_items, price_text, rupees
from app.actions.flows import Flows, read_name, read_phone
from app.actions.slots import asked_day, free_slots
from app.db.store import Store
from tests.helpers import make_pack

SUNDAY = datetime(2026, 12, 27, 9, 0)

SHOP = dict(
    id="shop", kind="shop", safety="general", actions=["search_catalog", "order_status", "return_request"],
    data={
        "catalog": [
            {"id": "1", "name": "Cotton Kurta", "price": 899, "category": "Kurtas", "sizes": ["M", "L"]},
            {"id": "2", "name": "Silk Kurta", "price": 125000, "category": "Kurtas"},
            {"id": "3", "name": "Veg Grilled", "price": 90, "category": "Sandwiches", "jain": True},
            {"id": "4", "name": "Garlic Toast", "price": None, "category": "Sandwiches"},
        ],
        "rules": [{"return_days": 7}],
        "orders": [
            {"id": "TL1001", "phone": "9876543210", "status": "delivered", "day_offset": -3, "items": ["Cotton Kurta"]},
            {"id": "TL1002", "phone": "9876543210", "status": "delivered", "day_offset": -8, "items": ["Silk Kurta"]},
            {"id": "TL1003", "phone": "9876543210", "status": "shipped", "day_offset": 2, "items": ["Silk Kurta"]},
            {"id": "TL1004", "phone": "9876543210", "status": "delivered", "day_offset": -1, "items": ["Socks"],
             "final_sale": True},
            {"id": "TL1005", "phone": "9876543210", "status": "delivered", "day_offset": -7, "items": ["Belt"]},
        ],
    },
)


@pytest.fixture
def clinic():
    store = Store(":memory:", now=lambda: SUNDAY)
    pack = make_pack()
    return Flows(pack, store), store, store.start_conversation(pack.id).id


@pytest.fixture
def shop():
    store = Store(":memory:", now=lambda: SUNDAY)
    pack = make_pack(**SHOP)
    return Flows(pack, store), store, store.start_conversation(pack.id).id


def flow_of(store, chat):
    return store.conversation(chat).flow


def test_rupees_uses_indian_grouping():
    assert [rupees(n) for n in (90, 1200, 125000, 12345678)] == ["Rs 90", "Rs 1,200", "Rs 1,25,000", "Rs 1,23,45,678"]


def test_price_text_comes_from_the_data():
    item = find_items(make_pack(), "root canal")[0]
    assert price_text(item) == "Rs 4,000 to 7,000 per tooth"
    assert item_line(item).endswith("The crown is not included.")
    assert price_text({"price": None}) == "ask us for the price"


@pytest.mark.parametrize("query,names", [
    ("kurta", ["Cotton Kurta", "Silk Kurta"]), ("cotton kurtas price", ["Cotton Kurta"]),
    ("coton kurta", ["Cotton Kurta"]), ("sandwiches", ["Veg Grilled", "Garlic Toast"]), ("laptop", []), ("", []),
])
def test_find_items(query, names):
    assert [i["name"] for i in find_items(make_pack(**SHOP), query)] == names


def test_filters():
    pack = make_pack(**SHOP)
    assert [i["name"] for i in find_items(pack, "", jain=True)] == ["Veg Grilled"]
    assert [i["name"] for i in find_items(pack, "kurta", max_price=1000)] == ["Cotton Kurta"]


def test_find_staff_by_problem():
    assert find_staff(make_pack(), "tooth pain")[0]["id"] == "asha"
    assert find_staff(make_pack(), "broken laptop") == []


@pytest.mark.parametrize("text", ["9876543210", "+91 98765 43210", "09876543210", "98765-43210", "call 9876543210",
                                  "९८७६५४३२१०"])
def test_phone_formats(text):
    assert read_phone(text) == "9876543210"


@pytest.mark.parametrize("text", ["12345", "1234567890", "987654321", "98765432101", ""])
def test_bad_phones(text):
    assert read_phone(text) is None


@pytest.mark.parametrize("text,name", [
    ("Rohan Mehta", "Rohan Mehta"), ("my name is asha", "Asha"), ("mera naam Ravi hai", "Ravi"), ("रवि शर्मा", "रवि शर्मा"),
    ("what is the price", None), ("is parking there?", None), ("kitna time lagega", None), ("12", None),
])
def test_names(text, name):
    assert read_name(text) == name


def test_days():
    today = date(2026, 12, 27)
    assert asked_day("kal subah", today) == date(2026, 12, 28)
    assert asked_day("on Wednesday", today) == date(2026, 12, 30)
    assert asked_day("monthly plan", today) is None


def test_slots_skip_closed_days_and_the_past():
    monday_noon = datetime(2026, 12, 28, 12, 0)
    store = Store(":memory:", now=lambda: monday_noon)
    slots = free_slots(make_pack(), store)
    assert slots and all(when > monday_noon and when.weekday() != 6 for when, _ in slots)
    assert all(10 <= when.hour < 13 for when, _ in slots)


def test_booking_from_start_to_request(clinic):
    flows, store, chat = clinic
    reply = flows.start("appointment", "book root canal tomorrow", "en", chat, item="root canal")
    slot = reply.buttons[0]["value"]
    assert slot.startswith("Mon 28 Dec")
    assert "name" in flows.answer(flow_of(store, chat), slot, "en", chat).text
    flows.answer(flow_of(store, chat), "Rohan", "en", chat)
    done = flows.answer(flow_of(store, chat), "98765 43210", "en", chat)
    assert done.done and done.text.startswith("Requested: Root canal treatment")
    assert "confirmed" not in done.text.lower()
    ticket = store.tickets("test-clinic")[0]
    assert (ticket.status, ticket.phone, ticket.data["slot"]) == ("requested", "9876543210", slot)
    assert flow_of(store, chat) is None
    again = flows.start("appointment", "root canal tomorrow", "en", chat, item="root canal")
    assert slot not in [b["value"] for b in again.buttons]


def test_slot_taken_by_someone_else_meanwhile(clinic):
    flows, store, chat = clinic
    slot = flows.start("appointment", "root canal", "en", chat, item="root canal").buttons[0]["value"]
    flows.answer(flow_of(store, chat), slot, "en", chat)
    flows.answer(flow_of(store, chat), "Rohan", "en", chat)
    when, staff_id, _ = flow_of(store, chat)["data"]["slot"]
    store.create_ticket("test-clinic", "other", "appointment", data={"when": when, "staff_id": staff_id})
    reply = flows.answer(flow_of(store, chat), "9876543210", "en", chat)
    assert "just taken" in reply.text and slot not in [b["value"] for b in reply.buttons]


def test_sunday_offers_other_days(clinic):
    flows, _, chat = clinic
    reply = flows.start("appointment", "cleaning on sunday", "en", chat, item="cleaning")
    assert "nothing free on Sunday 27 Dec" in reply.text
    assert all(not b["label"].startswith("Sun") for b in reply.buttons)


def test_question_in_the_middle_is_not_taken_as_a_name(clinic):
    flows, store, chat = clinic
    flows.start("ticket", "braces?", "en", chat)
    assert flows.answer(flow_of(store, chat), "how much is cleaning", "en", chat) is None
    assert flow_of(store, chat)["type"] == "ticket"


@pytest.mark.parametrize("text", ["cancel", "Cancel.", "rehne do", "never mind", "रद्द करें"])
def test_cancel(clinic, text):
    flows, store, chat = clinic
    flows.start("ticket", "braces?", "en", chat)
    assert flows.answer(flow_of(store, chat), text, "en", chat).done
    assert flow_of(store, chat) is None and store.tickets("test-clinic") == []


def test_wrong_phone_is_asked_again(clinic):
    flows, store, chat = clinic
    flows.start("ticket", "braces?", "en", chat)
    flows.answer(flow_of(store, chat), "Asha", "en", chat)
    assert "10-digit" in flows.answer(flow_of(store, chat), "98765", "en", chat).text
    assert flows.answer(flow_of(store, chat), "9876543210", "en", chat).done


def test_order_status_in_one_message(shop):
    flows, _, chat = shop
    reply = flows.start("order", "where is tl 1003, phone 98765 43210", "en", chat)
    assert "on the way" in reply.text and "Tuesday 29 Dec" in reply.text


def test_order_miss_gives_nothing_away(shop):
    flows, _, chat = shop
    wrong_phone = flows.start("order", "TL1003 9999999999", "en", chat)
    no_such_order = flows.start("order", "TL9999 9876543210", "en", chat)
    assert wrong_phone.text == no_such_order.text
    assert "Kurta" not in wrong_phone.text


@pytest.mark.parametrize("order,expected", [
    ("TL1002", "time is over"), ("TL1003", "hasn't been delivered"), ("TL1004", "can't be returned"),
])
def test_returns_that_are_refused(shop, order, expected):
    flows, store, chat = shop
    assert expected in flows.start("return", f"{order} 9876543210", "en", chat).text
    assert store.tickets("shop") == []


@pytest.mark.parametrize("order", ["TL1001", "TL1005"])
def test_return_inside_the_window(shop, order):
    flows, store, chat = shop
    assert "reason" in flows.start("return", f"return {order} 9876543210", "en", chat).text
    assert "Return requested" in flows.answer(flow_of(store, chat), "Size too small", "en", chat).text
    assert store.tickets("shop")[0].data == {"id": order, "reason": "Size too small"}


def test_named_items_uses_the_longest_phrase_the_customer_typed():
    catalog = [
        {"id": "a", "name": "Tooth removal", "price": 1000, "category": "x"},
        {"id": "b", "name": "Wisdom tooth surgery", "price": 5000, "category": "x", "aliases": ["akal daad", "akal"]},
        {"id": "c", "name": "Veg Cheese", "price": 50, "category": "x"},
        {"id": "d", "name": "Veg Cheese Frankie", "price": 65, "category": "x"},
    ]
    pack = make_pack(data={"catalog": catalog})
    assert [i["id"] for i in named_items(pack, "akal daad nikalne ka kharcha")] == ["b"]
    assert [i["id"] for i in named_items(pack, "Veg cheese frankie price?")] == ["d"]
    assert named_items(pack, "akal") == []


def test_item_line_says_when_something_is_out_of_stock():
    item = {"name": "Wrap Dress", "price": 1499, "sizes": ["S", "M"], "in_stock": False, "note": "Cotton."}
    assert item_line(item) == "Wrap Dress: Rs 1,499. Sizes S, M. Out of stock. Cotton."

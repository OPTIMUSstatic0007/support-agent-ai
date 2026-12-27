"""Conversations that need several details, asked one at a time."""

import re
from dataclasses import dataclass, field
from datetime import datetime

from app.actions import orders
from app.actions.catalog import find_items, find_staff
from app.actions.slots import asked_day, asked_part, day_label, free_slots, slot_label, spread
from app.db.store import Store
from app.language import Language
from app.packs import Pack
from app.replies import button, is_button, say

STEPS = {
    "ticket": ["name", "phone"],
    "enquiry": ["details", "name", "phone"],
    "appointment": ["service", "slot", "name", "phone"],
    "order": ["order_id", "order_phone"],
    "return": ["order_id", "order_phone", "reason"],
}
CANCEL = re.compile(
    r"^\W*(cancel( (it|this|that|booking|karo|kar do|please))?|stop|leave it|never ?mind|forget it|no thanks?|rehne do"
    r"|rahne do|chh?odo|nahi chahiye|mat karo|रहने दो|छोड़ो|नहीं चाहिए|रद्द करो|रद्द करें|कैंसिल( करो| करें)?)\W*$",
    re.I,
)
NOT_A_NAME = set(
    "what when where which who why how is are do does can will price cost open close timing timings yes no ok okay hello hi "
    "thanks thank please want need book appointment order return kya kab kaise kitna kitne kaha kahan kaun hai haan nahi "
    "chahiye help time today tomorrow kal aaj parking address location the a wait doctor clean cleaning menu".split()
)


@dataclass
class FlowReply:
    text: str
    buttons: list[dict] = field(default_factory=list)
    cards: list[dict] = field(default_factory=list)
    done: bool = False


def read_phone(text: str) -> str | None:
    digits = re.sub(r"\D", "", text.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if re.fullmatch(r"[6-9]\d{9}", digits) else None


def read_name(text: str) -> str | None:
    text = re.sub(
        r"^\s*(my name is|name is|i am|i'm|this is|it's|mera naam|naam|mera name|मेरा नाम|नाम)\s+", "", text, flags=re.I
    )
    text = re.sub(r"\s+(hai|hoon|hu|here|है|हूँ)\W*$", "", text, flags=re.I).strip(" .,!")
    words = text.split()
    if not 1 <= len(words) <= 4 or len(text) > 60 or "?" in text:
        return None
    if not all(re.fullmatch(r"[^\W\d_][\w.'\u0900-\u097F-]*", w) for w in words):
        return None
    if any(w.lower().strip(".") in NOT_A_NAME for w in words):
        return None
    return " ".join(w[:1].upper() + w[1:] for w in words)


class Flows:
    def __init__(self, pack: Pack, store: Store):
        self.pack = pack
        self.store = store

    def start(self, kind: str, text: str, language: Language, conversation_id: str, item: str = "") -> FlowReply:
        flow = {"type": kind, "data": {"text": text}}
        data = flow["data"]
        if kind == "enquiry" and re.search(r"\d", text) and len(text.split()) >= 3:
            data["details"] = text
        if kind == "appointment":
            staff = find_staff(self.pack, item) if item else []
            items = find_items(self.pack, item) if item else []
            if staff or items:
                data["service"] = items[0]["name"] if len(items) == 1 else item.strip().capitalize()
                data["staff"] = [p["id"] for p in staff]
            today = self.store.now().date()
            day = asked_day(text, today)
            data["day"] = day.isoformat() if day else None
            data["part"] = asked_part(text)
        if kind in ("order", "return"):
            data["order_id"] = orders.read_order_id(self.pack, re.sub(r"\d{10,}", " ", text))
            data["order_phone"] = next(
                (p for p in map(read_phone, re.findall(r"(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)", text)) if p), None
            )
        return self._advance(flow, language, conversation_id)

    def answer(self, flow: dict, text: str, language: Language, conversation_id: str) -> FlowReply | None:
        """Use the message for the current step. None means it wasn't an answer to what was asked."""
        if CANCEL.match(text) or is_button(text, "btn_cancel"):
            self._save(conversation_id, None)
            return FlowReply(say("cancelled", language), done=True)
        step = self._step(flow)
        data = flow["data"]
        problem = None
        if step in ("phone", "order_phone"):
            if phone := read_phone(text):
                data[step] = phone
            elif len(re.sub(r"\D", "", text)) >= 5:
                problem = "bad_phone"
            else:
                return None
        elif step == "name":
            if (name := read_name(text)) is None:
                return None
            data["name"] = name
        elif step == "slot":
            if (value := self._pick_slot(flow, text)) is None:
                today = self.store.now().date()
                day, part = asked_day(text, today), asked_part(text)
                if "?" in text or not (day or part):
                    return None
                data["day"] = day.isoformat() if day else data.get("day")
                data["part"] = part
            else:
                data["slot"] = value
        elif step == "service":
            if "?" in text or len(text) > 120:
                return None
            data["service"] = text.strip().rstrip(".")
            data["staff"] = [p["id"] for p in find_staff(self.pack, text)]
        elif step == "order_id":
            if (order_id := orders.read_order_id(self.pack, text)) is None:
                if not re.search(r"\d", text):
                    return None
                problem = "bad_order"
            else:
                data["order_id"] = order_id
        else:
            if text.rstrip().endswith("?"):
                return None
            data[step] = text.strip()
        if problem:
            self._save(conversation_id, flow)
            return FlowReply(
                say(problem, language, example=orders.order_example(self.pack)), [button("btn_cancel", language)]
            )
        return self._advance(flow, language, conversation_id)

    def ask(self, flow: dict, language: Language, conversation_id: str) -> FlowReply:
        """Repeat the current question, for example after answering something else in between."""
        return self._advance(flow, language, conversation_id)

    def _step(self, flow: dict) -> str | None:
        return next((s for s in STEPS[flow["type"]] if not flow["data"].get(s)), None)

    def _save(self, conversation_id: str, flow: dict | None) -> None:
        self.store.update_conversation(conversation_id, flow=flow)

    def _advance(self, flow: dict, language: Language, conversation_id: str) -> FlowReply:
        data = flow["data"]
        if data.get("order_id") and data.get("order_phone"):
            if finished := self._check_order(flow, language, conversation_id):
                return finished
        step = self._step(flow)
        if step is None:
            return self._finish(flow, language, conversation_id)
        cancel = button("btn_cancel", language)
        if step == "slot":
            return self._offer_slots(flow, language, conversation_id)
        self._save(conversation_id, flow)
        if step == "service":
            names = [i["name"] for i in self.pack.records("catalog") if i.get("popular")][:5]
            return FlowReply(say("ask_service", language), [{"label": n, "value": n} for n in names] + [cancel])
        key = {"details": "ask_details", "name": "ask_name", "phone": "ask_phone", "order_id": "ask_order",
               "order_phone": "ask_order_phone", "reason": "ask_reason"}[step]
        text = say(key, language, example=orders.order_example(self.pack), id=data.get("order_id"))
        return FlowReply(text, [cancel])

    # Appointments
    def _staff(self, flow: dict) -> list[dict]:
        ids = flow["data"].get("staff") or []
        return [p for p in self.pack.records("staff") if p["id"] in ids]

    def _offer_slots(self, flow: dict, language: Language, conversation_id: str) -> FlowReply:
        data = flow["data"]
        day = datetime.fromisoformat(data["day"]).date() if data.get("day") else None
        text = say("ask_slot", language)
        slots = free_slots(self.pack, self.store, self._staff(flow), day, data.get("part"))
        if not slots and (day or data.get("part")):
            slots = free_slots(self.pack, self.store, self._staff(flow))
            if day:
                text = say("closed_day", language, day=day_label(day))
        if not slots:
            self._save(conversation_id, None)
            return FlowReply(
                say("no_slots", language), [button("btn_yes_team", language)], done=True
            )
        shown = spread(slots if day else slots[:18])
        flow["options"] = {slot_label(w, p): [w.isoformat(), p["id"]] for w, p in shown}
        self._save(conversation_id, flow)
        labels = [{"label": label, "value": label} for label in flow["options"]]
        return FlowReply(text, labels + [button("btn_cancel", language)])

    def _pick_slot(self, flow: dict, text: str) -> list | None:
        options = flow.get("options", {})
        wanted = text.strip().lower()
        for label, value in options.items():
            if wanted == label.lower():
                return [*value, label]
        if re.fullmatch(r"\d", wanted) and 1 <= int(wanted) <= len(options):
            label = list(options)[int(wanted) - 1]
            return [*options[label], label]
        clock = re.search(r"\b(\d{1,2})(?:[:.](\d\d))? ?(am|pm|baje|बजे)?", wanted)
        if clock and (clock.group(2) or clock.group(3)):
            hour, minute = clock.group(1), clock.group(2) or "00"
            half = clock.group(3) if clock.group(3) in ("am", "pm") else "[ap]m"
            hits = [k for k in options if re.search(rf", {hour}:{minute} {half}", k)]
            if len(hits) == 1:
                return [*options[hits[0]], hits[0]]
        return None

    # Orders
    def _check_order(self, flow: dict, language: Language, conversation_id: str) -> FlowReply | None:
        """Finish an order question, or let a return go on to its reason."""
        data = flow["data"]
        today = self.store.now().date()
        order = orders.find_order(self.pack, data["order_id"], data["order_phone"])
        if order is None:
            self._save(conversation_id, None)
            return FlowReply(say("order_not_found", language), [button("btn_yes_team", language)], done=True)
        values = {
            "id": order["id"], "items": ", ".join(order["items"]), "limit": orders.return_days(self.pack),
            "day": day_label(orders.order_day(order, today)),
        }
        key = f"order_{order['status']}" if flow["type"] == "order" else orders.return_problem(self.pack, order, today)
        if key is None:
            return None
        self._save(conversation_id, None)
        offer_team = key == "return_not_delivered"
        return FlowReply(say(key, language, **values), [button("btn_yes_team", language)] if offer_team else [], done=True)

    def _finish(self, flow: dict, language: Language, conversation_id: str) -> FlowReply:
        data, kind = flow["data"], flow["type"]
        create = self.store.create_ticket
        if kind == "appointment":
            when, staff_id, label = data["slot"]
            person = [p for p in self.pack.records("staff") if p["id"] == staff_id]
            still_free = {w.isoformat() for w, _ in free_slots(self.pack, self.store, person)}
            if when not in still_free:
                data["slot"] = None
                again = self._offer_slots(flow, language, conversation_id)
                again.text = say("slot_taken", language)
                return again
            ticket = create(
                self.pack.id, conversation_id, "appointment", data["name"], data["phone"],
                {"service": data["service"], "slot": label, "when": when, "staff_id": staff_id},
            )
            text = say("appointment_done", language, service=data["service"], slot=label, phone=data["phone"], number=ticket.id)
        elif kind == "return":
            ticket = create(
                self.pack.id, conversation_id, "return", "", data["order_phone"],
                {"id": data["order_id"], "reason": data["reason"]},
            )
            text = say("return_done", language, id=data["order_id"], number=ticket.id)
        else:
            question = data.get("details") or data["text"]
            ticket = create(
                self.pack.id, conversation_id, "question" if kind == "ticket" else "enquiry",
                data["name"], data["phone"], {"question": question},
            )
            text = say("ticket_done", language, name=data["name"], phone=data["phone"], number=ticket.id)
        self._save(conversation_id, None)
        return FlowReply(text, done=True)

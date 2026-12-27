"""The path of one customer message, as a LangGraph graph."""

import re
from dataclasses import asdict, dataclass, field
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.actions.catalog import MAX_CARDS, find_items, find_staff, item_card, item_line, named_items
from app.actions.flows import FlowReply, Flows
from app.agent.prompts import ANSWER_SCHEMA, answer_prompt, business_facts, router_prompt, router_schema
from app.core.logging import logger
from app.db.store import Store
from app.language import Language, detect_language
from app.llm.base import LLM, ModelUnavailable
from app.packs import DAYS, Pack
from app.rag.index import PackIndex
from app.replies import button, is_button, say
from app.safety import asks_for_medicine, emergency_kind, names_medicine, unsupported_numbers

THANKS = re.compile(r"^\W*(ok(ay)?\W+)?(thanks?( you| u)?( so much| a lot)?|thx|dhanyavaad|dhanyawad|shukriya|धन्यवाद|शुक्रिया)\W*$", re.I)
GREETING = re.compile(r"^\W*(hi+|hello+|hey+|namaste|namaskar|good (morning|afternoon|evening)|नमस्ते|नमस्कार|हेलो)( there| ji| sir| madam)?\W*$", re.I)
YES = re.compile(r"^\W*(yes|yeah|yep|sure|ok|okay|haan?|ha ji|haan ji|ji|please do|kar do|kardo|theek hai|हाँ|हां|जी|ठीक है|कर दो)( please| ji)?\W*$", re.I)
FLOW_FOR_ACTION = {
    "book_appointment": "appointment",
    "order_status": "order",
    "return_request": "return",
    "enquiry": "enquiry",
}


@dataclass
class Reply:
    text: str
    route: str
    language: Language = "en"
    sources: list[str] = field(default_factory=list)
    cards: list[dict] = field(default_factory=list)
    buttons: list[dict] = field(default_factory=list)
    # What a plain "yes" should do next: "team", "book" or nothing.
    offer: str = ""
    item: str = ""

    def meta(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "text"}


class State(TypedDict, total=False):
    chat: str
    text: str
    language: Language
    history: list[dict]
    last_question: str
    last_meta: dict
    flow: dict | None
    plan: dict
    reply: Reply


class Agent:
    def __init__(self, pack: Pack, llm: LLM, index: PackIndex, store: Store, min_similarity: float = 0.45):
        self.pack, self.llm, self.index, self.store = pack, llm, index, store
        self.min_similarity = min_similarity
        self.flows = Flows(pack, store)
        self.graph = self._build()

    def _build(self):
        graph = StateGraph(State)
        for name in ("check", "shortcut", "continue_flow", "route", "documents", "action", "person", "finish"):
            graph.add_node(name, getattr(self, f"_{name}"))
        graph.add_edge(START, "check")
        for name, following in (("check", "continue_flow"), ("continue_flow", "shortcut"), ("shortcut", "route")):
            graph.add_conditional_edges(
                name, lambda s, n=following: "finish" if s.get("reply") else n, ["finish", following]
            )
        graph.add_conditional_edges(
            "route",
            lambda s: "finish" if s.get("reply") else s["plan"]["route"],
            ["finish", "documents", "action", "person"],
        )
        graph.add_conditional_edges("action", lambda s: "finish" if s.get("reply") else "documents", ["finish", "documents"])
        graph.add_edge("documents", "finish")
        graph.add_edge("person", "finish")
        graph.add_edge("finish", END)
        return graph.compile()

    def reply(self, chat_id: str, text: str) -> Reply:
        """Answer one message and save both sides of it."""
        chat = self.store.conversation(chat_id)
        earlier = self.store.messages(chat_id, limit=8)
        language = detect_language(text, chat.language if earlier else None)
        self.store.add_message(chat_id, "user", text)
        state: State = {
            "chat": chat_id,
            "text": text,
            "language": language,
            "history": [
                {"role": "user" if m.role == "user" else "assistant", "content": m.text} for m in earlier[-6:]
            ],
            "last_question": next((m.text for m in reversed(earlier) if m.role == "user"), ""),
            "last_meta": next((m.meta for m in reversed(earlier) if m.role == "assistant"), {}),
            "flow": chat.flow,
        }
        try:
            reply = self.graph.invoke(state)["reply"]
        except ModelUnavailable as exc:
            logger.warning(f"Model unavailable: {exc}")
            reply = self._offer_team("unavailable", language)
        except Exception:
            logger.exception("Agent failed")
            reply = self._offer_team("unavailable", language)
        reply.language = language
        self.store.update_conversation(chat_id, language=language)
        self.store.add_message(chat_id, "assistant", reply.text, **reply.meta())
        return reply

    # Steps
    def _check(self, state: State) -> dict:
        text, language = state["text"], state["language"]
        kind = emergency_kind(text)
        if kind == "self_harm" or (kind and self.pack.safety == "clinic"):
            return {"reply": self._emergency(kind, state)}
        if self.pack.safety == "clinic" and asks_for_medicine(text):
            return {"reply": self._medical_advice(language)}
        return {}

    def _emergency(self, kind: str, state: State) -> Reply:
        self.store.update_conversation(state["chat"], flow=None)
        return Reply(say("self_harm" if kind == "self_harm" else "emergency", state["language"]), "emergency")

    def _medical_advice(self, language: Language) -> Reply:
        return Reply(
            say("medical_advice", language), "medical_advice", buttons=[button("btn_book", language)], offer="book"
        )

    def _offer_team(self, key: str, language: Language) -> Reply:
        return Reply(
            say(key, language), "not_covered" if key == "not_covered" else key,
            buttons=[button("btn_yes_team", language)], offer="team",
        )

    def _from_flow(self, result: FlowReply, route: str) -> Reply:
        offer = "team" if any(is_button(b["value"], "btn_yes_team") for b in result.buttons) else ""
        return Reply(result.text, route, cards=result.cards, buttons=result.buttons, offer=offer)

    def _start_flow(self, kind: str, state: State, text: str, item: str = "") -> Reply:
        return self._from_flow(self.flows.start(kind, text, state["language"], state["chat"], item), kind)

    def _continue_flow(self, state: State) -> dict:
        if not state.get("flow"):
            return {}
        result = self.flows.answer(state["flow"], state["text"], state["language"], state["chat"])
        return {"reply": self._from_flow(result, state["flow"]["type"])} if result else {}

    def _shortcut(self, state: State) -> dict:
        """Buttons, greetings and a plain yes don't need the model."""
        text, language, last = state["text"], state["language"], state["last_meta"]
        if state.get("flow"):
            return {}
        yes = bool(YES.match(text))
        if is_button(text, "btn_yes_team") or (yes and last.get("offer") == "team"):
            return {"reply": self._start_flow("ticket", state, state["last_question"] or text)}
        if is_button(text, "btn_person"):
            question = state["last_question"]
            return {"reply": self._start_flow("ticket", state, question or "Wants to talk to a person")}
        if "book_appointment" in self.pack.actions and (
            is_button(text, "btn_book") or (yes and last.get("offer") == "book")
        ):
            return {"reply": self._start_flow("appointment", state, text, last.get("item", ""))}
        if THANKS.match(text):
            return {"reply": Reply(say("thanks", language), "smalltalk")}
        if GREETING.match(text):
            return {"reply": self._smalltalk(language)}
        return {}

    def _smalltalk(self, language: Language) -> Reply:
        buttons = [{"label": s, "value": s} for s in self.pack.suggestions[:3]]
        return Reply(say("smalltalk", language, name=self.pack.name), "smalltalk", buttons=buttons)

    def _route(self, state: State) -> dict:
        messages = [*state["history"], {"role": "user", "content": state["text"]}]
        plan = self.llm.chat_json(router_prompt(self.pack), messages, router_schema(self.pack))
        logger.debug(f"plan {plan}")
        route, language = plan["route"], state["language"]
        if self.pack.safety == "clinic" and route == "emergency":
            return {"reply": self._emergency("medical", state)}
        if self.pack.safety == "clinic" and route == "medical_advice":
            return {"reply": self._medical_advice(language)}
        if route == "smalltalk":
            return {"reply": self._smalltalk(language)}
        if route in self.pack.actions:
            plan |= {"route": "action", "action": route}
        elif route != "person":
            plan["route"] = "documents"
        return {"plan": plan}

    def _person(self, state: State) -> dict:
        return {"reply": self._start_flow("ticket", state, state["text"])}

    def _action(self, state: State) -> dict:
        plan, language = state["plan"], state["language"]
        action, item = plan["action"], str(plan["item"])
        if action == "search_catalog":
            limit = plan["max_price"] if plan["max_price"] and plan["max_price"] > 0 else None
            plain = not (limit or plan["jain"] or plan["vegan"])
            items = (named_items(self.pack, state["text"]) if plain else []) or find_items(
                self.pack, item, jain=plan["jain"], vegan=plan["vegan"], max_price=limit
            )
            if not items:
                return {}
            book = "book_appointment" in self.pack.actions
            buttons = [button("btn_book", language)] if book else []
            if len(items) == 1:
                text = say("one_item", language, line=item_line(items[0], language))
                return {"reply": Reply(text, "search_catalog", buttons=buttons, offer="book" if book else "",
                                       item=items[0]["name"], sources=["Price list"])}
            cards = [item_card(i, language) for i in items[:MAX_CARDS]]
            return {"reply": Reply(say("many_items", language), "search_catalog", cards=cards, buttons=buttons,
                                   sources=["Price list"])}
        if action == "find_department":
            staff = find_staff(self.pack, item)
            if not staff:
                return {}
            days = {d: d.capitalize() for d in DAYS}
            cards = [
                {"title": p["name"], "price": "", "note": p["department"],
                 "tags": [", ".join(days[d] for d in p["days"]), f"{p['from']} to {p['to']}"]}
                for p in staff[:3]
            ]
            return {"reply": Reply(
                say("department", language, department=staff[0]["department"]), "find_department", cards=cards,
                buttons=[button("btn_book", language)], offer="book", item=item,
            )}
        return {"reply": self._start_flow(FLOW_FOR_ACTION[action], state, state["text"], item)}

    def _documents(self, state: State) -> dict:
        plan, language = state["plan"], state["language"]
        question = str(plan["question"]).strip() or state["text"]
        hits = [h for h in self.index.search(question) if h.similarity >= self.min_similarity]
        passages = [("Business details", business_facts(self.pack))] + [
            (h.chunk.title, h.chunk.indexed_text) for h in hits
        ]
        system = answer_prompt(self.pack, passages, language, self.store.now())
        messages = [*state["history"][-4:], {"role": "user", "content": state["text"]}]
        allowed = "\n".join(text for _, text in passages) + f"\n{state['text']}\n{self.store.now():%d %Y}"
        for attempt in range(2):
            result = self.llm.chat_json(system, messages, ANSWER_SCHEMA)
            # The model sometimes repeats its source list inside the text.
            answer = re.sub(r"\s*([(\[]?\bsources?\b ?:? ?[\[(]?[\d, ]+[\])]*|\[[\d, ]+\])\.?\s*$", "", str(result["answer"]), flags=re.I).strip()
            if not result["answered"] or not answer:
                return {"reply": self._offer_team("not_covered", language)}
            if self.pack.safety == "clinic" and names_medicine(answer) and not names_medicine(allowed):
                return {"reply": self._medical_advice(language)}
            wrong = unsupported_numbers(answer, allowed)
            if not wrong:
                break
            logger.warning(f"Answer had numbers that are not in the sources: {sorted(wrong)}")
            system += f"\n\nYour last answer used {', '.join(sorted(wrong))}, which is not in the passages. Don't."
        else:
            return {"reply": self._offer_team("not_covered", language)}
        used = [n for n in result["sources"] if isinstance(n, int) and 0 <= n < len(passages)]
        return {"reply": Reply(answer, "documents", sources=list(dict.fromkeys(passages[n][0] for n in used)))}

    def _finish(self, state: State) -> dict:
        """If a booking was interrupted by a question, answer it and then ask for the missing detail again."""
        reply, before = state["reply"], state.get("flow")
        if not before or reply.route == "emergency":
            return {}
        now = self.store.conversation(state["chat"]).flow
        if now and now["type"] == before["type"] and reply.route != before["type"]:
            again = self.flows.ask(now, state["language"], state["chat"])
            reply.text = f"{reply.text}\n\n{again.text}"
            reply.buttons, reply.offer = again.buttons, ""
        return {"reply": reply}

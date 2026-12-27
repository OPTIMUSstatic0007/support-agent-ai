"""Price list, menu and department lookups."""

import re
from difflib import SequenceMatcher

from app.language import Language
from app.packs import Pack
from app.replies import say

FILLER = set(
    "a an and any are available can cost do does for get have how i in is it item items list me menu much my need of or "
    "please price prices rate rates show some tell the there to want we what which with you your buy".split()
)
MAX_CARDS = 6


def rupees(amount: float) -> str:
    """Indian digit grouping: 125000 becomes Rs 1,25,000."""
    whole = str(int(amount)) if float(amount).is_integer() else f"{amount:.2f}"
    whole, dot, paise = whole.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        whole = ",".join([*re.findall(r"\d{1,2}(?=(?:\d{2})*$)", head), tail])
    return f"Rs {whole}{dot}{paise}"


def price_text(item: dict, language: Language = "en") -> str:
    if item.get("price") is None:
        return say("price_unknown", language)
    text = rupees(item["price"])
    if item.get("price_to"):
        text += f" to {rupees(item['price_to'])[3:]}"
    return f"{text} {item['unit']}" if item.get("unit") else text


def _words(text: str) -> list[str]:
    words = [w for w in re.findall(r"[\w]+", text.lower()) if w not in FILLER]
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]


def _same(a: str, b: str) -> bool:
    return a == b or (min(len(a), len(b)) > 3 and SequenceMatcher(None, a, b).ratio() >= 0.84)


def _score(query: list[str], name: str) -> float:
    target = _words(name)
    if not query or not target:
        return 0
    in_name = sum(any(_same(q, t) for t in target) for q in query) / len(query)
    in_query = sum(any(_same(q, t) for q in query) for t in target) / len(target)
    return 0.6 * in_name + 0.4 * in_query


def find_items(pack: Pack, query: str, *, jain=False, vegan=False, max_price: float | None = None) -> list[dict]:
    """Best matches first. An empty query with a filter lists everything that passes the filter."""
    words = _words(query)
    if not words and not (jain or vegan or max_price):
        return []
    scored = []
    for position, item in enumerate(pack.records("catalog")):
        if jain and not item.get("jain") or vegan and not item.get("vegan"):
            continue
        if max_price and (item.get("price") is None or item["price"] > max_price):
            continue
        names = [item["name"], *item.get("aliases", [])]
        score = max(_score(words, n) for n in names) if words else 0.7
        if words:
            score = max(score, 0.95 * _score(words, item.get("category", "")))
        if score >= 0.6:
            scored.append((-score, position, item))
    scored.sort(key=lambda row: row[:2])
    if not scored:
        return []
    top = -scored[0][0]
    # An exact name beats partial matches, so "root canal" doesn't also list "canal X-ray".
    return [item for score, _, item in scored if -score >= (0.99 if top >= 0.99 else top - 0.15)]


def named_items(pack: Pack, text: str) -> list[dict]:
    """Items whose name or alias of two or more words is in the customer's own words, longest first.

    The model translates what people type, and a phrase such as "akal daad" can come back as something broader.
    """
    words = f" {' '.join(_words(text))} "
    best, found = 1, []
    for item in pack.records("catalog"):
        names = [_words(name) for name in (item["name"], *item.get("aliases", []))]
        length = max((len(n) for n in names if f" {' '.join(n)} " in words), default=0)
        if length > best:
            best, found = length, [item]
        elif length == best and length > 1:
            found.append(item)
    return found


def _tags(item: dict) -> list[str]:
    tags = [t for t, on in (("Jain option", item.get("jain")), ("Vegan", item.get("vegan"))) if on]
    if item.get("sizes"):
        tags.append("Sizes " + ", ".join(map(str, item["sizes"])))
    if item.get("in_stock") is False:
        tags.append("Out of stock")
    return tags


def item_card(item: dict, language: Language = "en") -> dict:
    return {"title": item["name"], "price": price_text(item, language), "note": item.get("note", ""), "tags": _tags(item)}


def item_line(item: dict, language: Language = "en") -> str:
    parts = [f"{item['name']}: {price_text(item, language)}", *_tags(item)]
    line = " ".join(f"{part}." for part in parts)
    return f"{line} {item['note']}" if item.get("note") else line


def find_staff(pack: Pack, query: str) -> list[dict]:
    """People whose department or list of treated problems matches."""
    words = _words(query)
    scored = []
    for person in pack.records("staff"):
        names = [person["department"], person["name"], *person.get("treats", [])]
        score = max(_score(words, n) for n in names)
        if score >= 0.6:
            scored.append((score, person))
    scored.sort(key=lambda row: -row[0])
    return [p for s, p in scored if s >= scored[0][0] - 0.1]

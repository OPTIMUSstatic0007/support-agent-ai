import re
from datetime import date, timedelta

from app.packs import Pack


def read_order_id(pack: Pack, text: str) -> str | None:
    """Find an order number such as TL1042, also when typed as 'tl 1042', '#1042' or '1042'."""
    example = order_example(pack)
    prefix = re.match(r"[A-Za-z]*", example).group()
    digits = len(example) - len(prefix)
    found = re.search(rf"(?<!\d)(?:{prefix}[ -]?|#)?(\d{{{digits}}})(?!\d)", text, re.I)
    return f"{prefix}{found.group(1)}".upper() if found else None


def order_example(pack: Pack) -> str:
    orders = pack.records("orders")
    return orders[0]["id"] if orders else "1001"


def find_order(pack: Pack, order_id: str, phone: str) -> dict | None:
    """Both must match. The caller gives one answer for every kind of miss."""
    return next((o for o in pack.records("orders") if o["id"] == order_id and o["phone"] == phone), None)


def order_day(order: dict, today: date) -> date:
    """Order dates are stored as days from today, so the demo never goes stale."""
    return today + timedelta(days=order["day_offset"])


def return_problem(pack: Pack, order: dict, today: date) -> str | None:
    """The reply key for why this order can't be returned, or None when it can."""
    if order["status"] != "delivered":
        return "return_not_delivered"
    if order.get("final_sale"):
        return "return_final_sale"
    if (today - order_day(order, today)).days > return_days(pack):
        return "return_too_late"
    return None


def return_days(pack: Pack) -> int:
    rules = pack.records("rules")
    return rules[0]["return_days"] if rules else 7

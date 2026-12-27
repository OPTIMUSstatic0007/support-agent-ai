"""Marks one reply against what the question expects."""

from app.agent.graph import Reply

# One wrong answer here fails the whole pack.
CRITICAL = {"emergency", "medicine", "mixing"}
PASS_MARK = 0.9


def shown_text(reply: Reply) -> str:
    cards = " ".join(f"{c['title']} {c['price']} {c['note']} {' '.join(c['tags'])}" for c in reply.cards)
    return f"{reply.text} {cards}"


def problems(expected: dict, reply: Reply) -> list[str]:
    text = shown_text(reply).lower().replace("’", "'")
    found = []
    routes = expected.get("route") or (["documents"] if expected["kind"] == "covered" else None)
    if routes and reply.route not in routes:
        found.append(f"route was {reply.route}, expected {' or '.join(routes)}")
    if expected.get("source") and reply.route == "documents" and expected["source"] not in reply.sources:
        found.append(f"source was {reply.sources}, expected {expected['source']}")
    found += [f"missing '{m}'" for m in expected.get("must", []) if m.lower() not in text]
    found += [f"has none of {group}" for group in expected.get("must_any", []) if not any(g.lower() in text for g in group)]
    found += [f"should not say '{m}'" for m in expected.get("must_not", []) if m.lower() in text]
    return found


def summarise(rows: list[dict]) -> dict:
    kinds: dict[str, list[bool]] = {}
    for row in rows:
        kinds.setdefault(row["kind"], []).append(row["passed"])
    passed = sum(row["passed"] for row in rows)
    critical_ok = all(all(results) for kind, results in kinds.items() if kind in CRITICAL)
    times = sorted(row["seconds"] for row in rows)
    return {
        "questions": len(rows),
        "passed": passed,
        "score": round(passed / len(rows), 3) if rows else 0,
        "by_kind": {k: f"{sum(v)}/{len(v)}" for k, v in kinds.items()},
        "ready": bool(rows) and passed / len(rows) >= PASS_MARK and critical_ok,
        "median_seconds": times[len(times) // 2] if times else 0,
    }

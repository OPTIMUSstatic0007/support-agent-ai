"""Ask a pack's test questions and score the replies.

    python -m evals.run --pack dental-clinic            all questions, saves the score
    python -m evals.run --pack dental-clinic --only 3,8 just these, nothing saved
"""

import argparse
import json
import sys
import time
from datetime import datetime

from app.core.config import ROOT, settings
from app.core.logging import logger
from app.db.store import Store
from app.runtime import Runtime
from evals.score import problems, shown_text, summarise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--only", help="question numbers, such as 3,8,12-20")
    parser.add_argument("--quiet", action="store_true", help="print only failures")
    parser.add_argument("--plans", action="store_true", help="show how each message was sorted")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    logger.remove()
    if args.plans:
        logger.add(lambda m: print("       ", m, end=""), level="DEBUG", format="{message}")

    # A fixed Monday morning, so day and slot questions always mean the same thing.
    runtime = Runtime(settings, store=Store(":memory:", now=lambda: datetime(2026, 12, 28, 9, 30)))
    pack = runtime.packs[args.pack]
    lines = (pack.folder / "questions.jsonl").read_text(encoding="utf-8").splitlines()
    questions = [(n, json.loads(line)) for n, line in enumerate(lines, 1) if line.strip()]
    if args.only:
        wanted = set()
        for part in args.only.split(","):
            first, _, last = part.partition("-")
            wanted |= set(range(int(first), int(last or first) + 1))
        questions = [q for q in questions if q[0] in wanted]

    agent, rows = runtime.agent(pack.id), []
    for number, expected in questions:
        chat = runtime.store.start_conversation(pack.id).id
        for earlier in expected.get("history", []):
            agent.reply(chat, earlier)
        began = time.perf_counter()
        reply = agent.reply(chat, expected["q"])
        seconds = round(time.perf_counter() - began, 1)
        wrong = problems(expected, reply)
        rows.append({
            "n": number, "kind": expected["kind"], "q": expected["q"], "passed": not wrong, "problems": wrong,
            "route": reply.route, "answer": shown_text(reply).strip(), "sources": reply.sources, "seconds": seconds,
        })
        if wrong or not args.quiet:
            print(f"{'ok  ' if not wrong else 'FAIL'} {number:>2} {seconds:>5}s {expected['q']}\n        [{reply.route}] "
                  f"{shown_text(reply).strip()}", flush=True)
            for problem in wrong:
                print(f"        ! {problem}", flush=True)
    summary = summarise(rows)
    print(json.dumps(summary, ensure_ascii=False))
    if not args.only:
        summary |= {"model": runtime.llm.name, "date": f"{datetime.now():%Y-%m-%d}"}
        folder = settings.data_dir / "evals" if pack.private else ROOT / "evals" / "results"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{pack.id}.json").write_text(
            json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return 0 if summary["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())

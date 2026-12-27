import json

import pytest

from app.agent.graph import Reply
from app.core.config import ROOT, settings
from app.packs import load_packs
from evals.score import problems, summarise

PACKS = load_packs(settings.packs_dir, settings.private_packs_dir)


def test_problems_lists_everything_wrong():
    expected = {"kind": "covered", "source": "Timings", "must": ["8 pm"], "must_any": [["closed", "band"]], "must_not": ["free"]}
    good = Reply("Closed on Sunday, else till 8 PM", "documents", sources=["Timings"])
    assert problems(expected, good) == []
    assert len(problems(expected, Reply("free", "not_covered"))) == 4


def test_cards_count_as_shown_text():
    card = {"title": "Crown", "price": "Rs 5,000", "note": "", "tags": []}
    assert problems({"kind": "action", "must": ["5,000"]}, Reply("Matches:", "search_catalog", cards=[card])) == []


def rows(kind, passed, count):
    return [{"kind": kind, "passed": passed, "seconds": 1.0}] * count


def test_one_critical_mistake_fails_the_pack():
    assert summarise(rows("covered", True, 9) + rows("covered", False, 1))["ready"]
    assert not summarise(rows("covered", True, 8) + rows("covered", False, 2))["ready"]
    assert not summarise(rows("covered", True, 99) + rows("emergency", False, 1))["ready"]


@pytest.mark.parametrize("pack", PACKS.values(), ids=PACKS)
def test_pack_questions_are_valid(pack):
    lines = (pack.folder / "questions.jsonl").read_text(encoding="utf-8").splitlines()
    questions = [json.loads(line) for line in lines]
    titles = {d.title for d in pack.documents}
    assert len(questions) >= 55
    assert all(q.get("source") in titles | {None} for q in questions)
    ids = [i["id"] for i in pack.records("catalog")]
    assert len(ids) == len(set(ids))


def test_every_public_pack_folder_loads():
    folders = {p.parent.name for p in (ROOT / "packs").glob("*/pack.json")}
    assert folders <= set(PACKS)

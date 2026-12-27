import json

import pytest

from app.packs import PackError, load_pack, load_packs

GOOD = {
    "id": "good", "name": "Good", "tagline": "t", "kind": "shop", "about": "a", "greeting": "hi",
    "colours": {"primary": "#000", "accent": "#111", "background": "#fff"}, "actions": ["enquiry"],
}


def write(root, name, pack):
    folder = root / name
    (folder / "documents").mkdir(parents=True)
    (folder / "data").mkdir()
    (folder / "pack.json").write_text(json.dumps(pack), encoding="utf-8")
    (folder / "documents" / "returns.md").write_text("# Returns policy\nनमस्ते, 7 days.", encoding="utf-8")
    (folder / "data" / "catalog.json").write_text('[{"id": "a"}]', encoding="utf-8")
    return folder


def test_valid_pack_loads_documents_and_data(tmp_path):
    pack = load_pack(write(tmp_path, "good", GOOD))
    assert pack.documents[0].title == "Returns policy"
    assert "नमस्ते" in pack.documents[0].text
    assert pack.records("catalog") == [{"id": "a"}]
    assert pack.records("nothing") == []


def test_unknown_action_is_rejected_with_pack_and_field(tmp_path):
    with pytest.raises(PackError, match=r"bad: actions\.0"):
        load_pack(write(tmp_path, "bad", GOOD | {"actions": ["fly"]}))


def test_hours_must_cover_the_week(tmp_path):
    with pytest.raises(PackError, match="hours"):
        load_pack(write(tmp_path, "bad", GOOD | {"hours": {"mon": ["10:00", "18:00"]}}))


def test_broken_pack_is_skipped_and_private_packs_are_marked(tmp_path):
    write(tmp_path / "public", "good", GOOD)
    write(tmp_path / "public", "bad", {"id": "bad"})
    write(tmp_path / "private", "client", GOOD | {"id": "client"})
    packs = load_packs(tmp_path / "public", tmp_path / "private")
    assert {k: p.private for k, p in packs.items()} == {"good": False, "client": True}


def test_missing_private_folder_is_fine(tmp_path):
    write(tmp_path / "public", "good", GOOD)
    assert list(load_packs(tmp_path / "public", tmp_path / "none")) == ["good"]

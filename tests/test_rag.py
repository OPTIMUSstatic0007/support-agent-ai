from app.llm.fake import FakeLLM
from app.packs import Document
from app.rag.chunk import MAX_CHARS, split_document
from app.rag.index import PackIndex
from tests.helpers import make_pack


def test_heading_stays_with_its_text():
    chunks = split_document(make_pack().documents[0])
    parking = next(c for c in chunks if "6 cars" in c.text)
    assert (parking.title, parking.heading) == ("Timings", "Parking")
    assert "Parking" in parking.indexed_text


def test_long_text_is_split_without_losing_words():
    text = " ".join(f"word{i}" for i in range(600))
    chunks = split_document(Document(title="T", filename="t.md", text=text))
    assert all(len(c.text) <= MAX_CHARS for c in chunks)
    assert " ".join(c.text for c in chunks) == text


def test_exact_code_is_found_by_keyword(tmp_path):
    docs = [Document(title=f"Doc {i}", filename=f"{i}.md", text=f"General text number {i}.") for i in range(20)]
    docs.append(Document(title="Codes", filename="c.md", text="Coupon ZX9914 gives free delivery."))
    index = PackIndex(make_pack(id="codes", documents=docs), FakeLLM(), tmp_path)
    index.build()
    assert "ZX9914" in index.search("does zx9914 work")[0].chunk.text


def test_packs_never_return_each_others_text(tmp_path):
    llm = FakeLLM()
    a = PackIndex(make_pack(id="a", documents=[Document(title="Returns", filename="r.md", text="Seven days A")]), llm, tmp_path)
    b = PackIndex(make_pack(id="b", documents=[Document(title="Returns", filename="r.md", text="Ten days B")]), llm, tmp_path)
    a.build(), b.build()
    assert [h.chunk.text for h in a.search("returns days")] == ["Seven days A"]
    assert [h.chunk.text for h in b.search("returns days")] == ["Ten days B"]


def test_only_changed_documents_are_embedded_again(tmp_path):
    llm, pack = FakeLLM(), make_pack(id="again")
    assert PackIndex(pack, llm, tmp_path).build() == 2
    index = PackIndex(pack, llm, tmp_path)
    assert index.build() == 0
    assert index.build(extra=[Document(title="New", filename="n.md", text="Fresh news")]) == 1
    assert index.search("fresh news")[0].chunk.title == "New"
    index.build()
    assert all(h.chunk.title != "New" for h in index.search("fresh news"))


def test_each_embedding_model_has_its_own_index(tmp_path):
    one, two = FakeLLM(), FakeLLM()
    two.embed_name = "other"
    pack = make_pack(id="models")
    assert PackIndex(pack, one, tmp_path).build() == 2
    assert PackIndex(pack, two, tmp_path).build() == 2


def test_odd_queries_do_not_crash(tmp_path):
    index = PackIndex(make_pack(id="odd"), FakeLLM(), tmp_path)
    index.build()
    assert index.search("???") == []
    for query in ['"', 'a" OR b*', "NEAR(", "the of", "पार्किंग है क्या"]:
        index.search(query)

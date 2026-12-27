import hashlib
from dataclasses import dataclass

from app.packs import Document

MAX_CHARS = 900


@dataclass(frozen=True)
class Chunk:
    id: str
    title: str
    heading: str
    text: str
    filename: str

    @property
    def indexed_text(self) -> str:
        head = self.title if self.heading in ("", self.title) else f"{self.title} > {self.heading}"
        return f"{head}\n{self.text}"


def _pieces(text: str) -> list[str]:
    """Join paragraphs up to MAX_CHARS. A longer paragraph is cut at a space."""
    pieces, current = [], ""
    for paragraph in (p.strip() for p in text.split("\n\n")):
        while len(paragraph) > MAX_CHARS:
            cut = paragraph.rfind(" ", 0, MAX_CHARS)
            cut = cut if cut > 0 else MAX_CHARS
            if current:
                pieces.append(current)
                current = ""
            pieces.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        if not paragraph:
            continue
        if current and len(current) + len(paragraph) + 2 > MAX_CHARS:
            pieces.append(current)
            current = paragraph
        else:
            current = f"{current}\n\n{paragraph}" if current else paragraph
    if current:
        pieces.append(current)
    return pieces


def split_document(doc: Document) -> list[Chunk]:
    """One or more chunks per heading, so a passage always travels with its heading."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in doc.text.splitlines():
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
            sections.append(("" if heading == doc.title else heading, []))
        else:
            sections[-1][1].append(line)
    chunks, seen = [], set()
    for heading, lines in sections:
        for piece in _pieces("\n".join(lines)):
            digest = hashlib.sha256(f"{doc.filename}|{doc.title}|{heading}|{piece}".encode()).hexdigest()[:24]
            if digest not in seen:
                seen.add(digest)
                chunks.append(Chunk(digest, doc.title, heading, piece, doc.filename))
    return chunks

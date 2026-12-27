"""A pack is a folder that turns the agent into one particular business."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.core.logging import logger

ActionName = Literal[
    "search_catalog",
    "find_department",
    "book_appointment",
    "order_status",
    "return_request",
    "enquiry",
]
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class PackError(ValueError):
    pass


class Document(BaseModel):
    title: str
    filename: str
    text: str


class Colours(BaseModel):
    primary: str
    accent: str
    background: str


class Pack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    tagline: str
    kind: str
    about: str
    colours: Colours
    greeting: str
    actions: list[ActionName] = []
    safety: Literal["clinic", "general"] = "general"
    demo_label: str = "Demo"
    contact: dict[str, str | None] = {}
    # A day maps to ["10:00", "20:00"] or null when closed. The whole field is null when hours are unknown.
    hours: dict[str, tuple[str, str] | None] | None = None
    suggestions: list[str] = []
    documents: list[Document] = []
    data: dict[str, list[dict]] = {}
    folder: Path | None = None
    private: bool = False

    @field_validator("hours")
    @classmethod
    def every_day_listed(cls, value):
        if value is not None and set(value) != set(DAYS):
            raise ValueError(f"hours must list every day: {', '.join(DAYS)}")
        return value

    def records(self, name: str) -> list[dict]:
        return self.data.get(name, [])


def read_document(path: Path) -> Document:
    text = path.read_text(encoding="utf-8").strip()
    first = text.splitlines()[0] if text else ""
    title = first.lstrip("# ").strip() if first.startswith("#") else path.stem.replace("-", " ").capitalize()
    return Document(title=title, filename=path.name, text=text)


def load_pack(folder: Path, private: bool = False) -> Pack:
    try:
        raw = json.loads((folder / "pack.json").read_text(encoding="utf-8"))
        raw["documents"] = [read_document(p) for p in sorted((folder / "documents").glob("*.md"))]
        raw["data"] = {
            p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "data").glob("*.json"))
        }
        return Pack(**raw, folder=folder, private=private)
    except ValidationError as exc:
        fields = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        raise PackError(f"{folder.name}: {fields}") from exc
    except (OSError, ValueError) as exc:
        raise PackError(f"{folder.name}: {exc}") from exc


def load_packs(packs_dir: Path, private_dir: Path | None = None) -> dict[str, Pack]:
    """Load every pack. A broken pack is logged and left out so the others still work."""
    packs: dict[str, Pack] = {}
    for root, private in ((packs_dir, False), (private_dir, True)):
        if root is None or not root.is_dir():
            continue
        for folder in sorted(p for p in root.iterdir() if (p / "pack.json").is_file()):
            try:
                pack = load_pack(folder, private)
            except PackError as exc:
                logger.error(f"Pack skipped: {exc}")
                continue
            if pack.id in packs:
                logger.error(f"Pack skipped: {folder.name} repeats the id {pack.id}")
                continue
            packs[pack.id] = pack
    return packs

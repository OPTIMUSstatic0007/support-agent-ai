"""Everything that lives as long as the server: packs, the model, storage and one agent per pack."""

import re
import threading
from pathlib import Path

from app.agent.graph import Agent
from app.core.config import Settings
from app.core.logging import logger
from app.db.store import Store
from app.llm.base import LLM, ModelUnavailable
from app.llm.factory import get_llm
from app.packs import Document, Pack, load_packs, read_document
from app.rag.index import PackIndex


class Runtime:
    def __init__(self, config: Settings, llm: LLM | None = None, store: Store | None = None):
        self.config = config
        self.packs = load_packs(config.packs_dir, config.private_packs_dir)
        self.llm = llm or get_llm(config)
        self.store = store or Store(config.data_dir / "support.db")
        self._agents: dict[str, Agent] = {}
        self._lock = threading.RLock()

    # Packs
    @property
    def active(self) -> Pack | None:
        for pack_id in (self.store.active_pack(), self.config.default_pack, next(iter(self.packs), None)):
            if pack_id in self.packs:
                return self.packs[pack_id]
        return None

    def agent(self, pack_id: str) -> Agent:
        with self._lock:
            if pack_id not in self._agents:
                pack = self.packs[pack_id]
                index = PackIndex(pack, self.llm, self.config.data_dir)
                index.build(self.uploads(pack_id))
                self._agents[pack_id] = Agent(pack, self.llm, index, self.store, self.config.min_similarity)
            return self._agents[pack_id]

    def switch(self, pack_id: str) -> Pack:
        """Get the new business ready first, so a failure leaves the current one running."""
        self.agent(pack_id)
        self.store.set_active_pack(pack_id)
        return self.packs[pack_id]

    def warm_up(self) -> None:
        """Prepare every pack in the background so switching is instant."""
        order = sorted(self.packs, key=lambda i: self.active is None or i != self.active.id)
        for pack_id in order:
            try:
                self.agent(pack_id)
            except ModelUnavailable as exc:
                logger.warning(f"Not ready yet: {pack_id}: {exc}")
                return
        try:
            self.llm.chat_json(
                "Reply with ok.", [{"role": "user", "content": "ok"}],
                {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]},
            )
            logger.info("Model loaded, all packs ready")
        except ModelUnavailable as exc:
            logger.warning(f"Model not ready: {exc}")

    # Documents added on the owner page
    def _upload_dir(self, pack_id: str) -> Path:
        return self.config.data_dir / "uploads" / pack_id

    def uploads(self, pack_id: str) -> list[Document]:
        folder = self._upload_dir(pack_id)
        return [read_document(p) for p in sorted(folder.glob("*.md"))] if folder.is_dir() else []

    def add_upload(self, pack_id: str, filename: str, text: str) -> Document:
        title = re.sub(r"\s+", " ", Path(filename.replace("\\", "/")).stem.replace("-", " ").replace("_", " ")).strip()
        title = re.sub(r"[#<>]", "", title)[:80].strip() or "Document"
        slug = re.sub(r"[^\w]+", "-", title.lower()).strip("-")[:60] or "document"
        folder = self._upload_dir(pack_id)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{slug}.md"
        before = path.read_text(encoding="utf-8") if path.exists() else None
        path.write_text(text if text.lstrip().startswith("#") else f"# {title}\n\n{text}", encoding="utf-8")
        try:
            self._reindex(pack_id)
        except ModelUnavailable:
            path.unlink() if before is None else path.write_text(before, encoding="utf-8")
            raise
        return read_document(path)

    def delete_upload(self, pack_id: str, filename: str) -> bool:
        path = next((p for p in self._upload_dir(pack_id).glob("*.md") if p.name == filename), None)
        if path is None:
            return False
        path.unlink()
        self._reindex(pack_id)
        return True

    def _reindex(self, pack_id: str) -> None:
        with self._lock:
            self.agent(pack_id).index.build(self.uploads(pack_id))

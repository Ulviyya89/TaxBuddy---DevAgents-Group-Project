"""Tax source documents and how they are split into retrievable chunks.

A document is one official web page saved by ``app.rag.ingest`` as JSON in
``data/tax_docs/``: ``{id, title, url, publisher, retrieved_on, sections: [{heading,
paragraphs}]}``. Chunks follow the page's own structure (one heading's paragraphs),
capped at ``max_chars`` and split on paragraph, then sentence, boundaries.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_CHARS = 900


@dataclass(frozen=True)
class Section:
    heading: str
    paragraphs: list[str]


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    url: str
    publisher: str
    sections: list[Section]
    retrieved_on: str | None = None


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    title: str
    url: str
    heading: str
    text: str

    @property
    def embedding_text(self) -> str:
        """Text to embed: the page title and heading give the passage its context."""
        return f"{self.title}. {self.heading}. {self.text}"


def load_documents(directory: str | Path) -> list[Document]:
    """Load every ``*.json`` document in ``directory``, sorted by id."""
    documents = []
    for path in sorted(Path(directory).glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        documents.append(
            Document(
                id=raw["id"],
                title=raw["title"],
                url=raw["url"],
                publisher=raw.get("publisher", ""),
                sections=[Section(s["heading"], list(s["paragraphs"])) for s in raw["sections"]],
                retrieved_on=raw.get("retrieved_on"),
            )
        )
    return documents


def _split_long(paragraph: str, max_chars: int) -> list[str]:
    if len(paragraph) <= max_chars:
        return [paragraph]
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
        if current and len(current) + 1 + len(sentence) > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def chunk_document(document: Document, max_chars: int = DEFAULT_MAX_CHARS) -> list[Chunk]:
    """Split a document into chunks that never cross a section heading."""
    chunks: list[Chunk] = []
    for section in document.sections:
        current = ""
        parts = [p for para in section.paragraphs for p in _split_long(para.strip(), max_chars) if p]
        for part in parts:
            if current and len(current) + 1 + len(part) > max_chars:
                chunks.append(_make_chunk(document, section.heading, current, len(chunks)))
                current = part
            else:
                current = f"{current}\n{part}".strip()
        if current:
            chunks.append(_make_chunk(document, section.heading, current, len(chunks)))
    return chunks


def _make_chunk(document: Document, heading: str, text: str, index: int) -> Chunk:
    return Chunk(
        id=f"{document.id}#{index}",
        doc_id=document.id,
        title=document.title,
        url=document.url,
        heading=heading,
        text=text,
    )

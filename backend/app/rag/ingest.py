"""Download the official tax pages in data/tax_sources.json into data/tax_docs/.

Run from the repository root:

    .venv/bin/python -m app.rag.ingest            # (with PYTHONPATH=backend)

Each page's main content is saved as structured JSON (headings and paragraphs) with
its URL and retrieval date, so retrieval works offline and answers can cite the page.
Content is reproduced from Canada.ca and Ontario.ca for non-commercial educational use.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, Tag

REPO_ROOT = Path(__file__).resolve().parents[3]
SOURCES_FILE = REPO_ROOT / "data" / "tax_sources.json"
DOCS_DIR = REPO_ROOT / "data" / "tax_docs"

SKIP_HEADINGS = {
    "on this page",
    "page details",
    "related information",
    "related links",
    "related topics",
    "forms and publications",
    "table of contents",
    "ask for an alternate format",
    "date modified",
}
STOP_HEADINGS = {"page details"}
TEXT_TAGS = ["h1", "h2", "h3", "h4", "p", "li", "tr"]

log = logging.getLogger(__name__)


def fetch(url: str, client: httpx.Client) -> str:
    """Fetch a page's HTML. Raises httpx.HTTPError on a network or HTTP error."""
    response = client.get(url)
    response.raise_for_status()
    return response.text


def _text(element: Tag) -> str:
    if element.name == "tr":
        cells = [c.get_text(" ", strip=True) for c in element.find_all(["th", "td"])]
        return " | ".join(c for c in cells if c)
    return " ".join(element.get_text(" ", strip=True).split())


def parse_sections(html: str) -> list[dict]:
    """Extract ``[{heading, paragraphs}]`` from a page's ``<main>`` element.

    Navigation, nested duplicates and page-footer sections are skipped. Text before
    the first subheading is filed under the page's ``h1``.
    """
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup.body or soup
    sections: list[dict] = []
    heading, paragraphs, skipping = "Overview", [], False
    parents: dict[int, str] = {}
    for element in main.find_all(TEXT_TAGS):
        if element.find_parent(["nav", "aside"]) or element.find_parent(["p", "li", "tr"]):
            continue
        text = _text(element)
        if not text:
            continue
        if element.name in ("h1", "h2", "h3", "h4"):
            key = text.casefold().replace("skip this page navigation", "").strip()
            if key in STOP_HEADINGS:
                break
            if paragraphs and not skipping:
                sections.append({"heading": heading, "paragraphs": paragraphs})
            level = int(element.name[1])
            skipping = key in SKIP_HEADINGS
            if level == 1:
                parents.clear()
                heading = text
            else:
                for lvl in [k for k in parents if k >= level]:
                    del parents[lvl]
                if skipping:
                    heading = text
                else:
                    parents[level] = text
                    heading = " > ".join(parents[lvl] for lvl in sorted(parents))
            paragraphs = []
        elif not skipping:
            paragraphs.append(text)
    if paragraphs and not skipping:
        sections.append({"heading": heading, "paragraphs": paragraphs})
    return sections


def ingest(sources_file: Path = SOURCES_FILE, out_dir: Path = DOCS_DIR) -> int:
    """Fetch every source and write one JSON file per page. Returns the failure count."""
    sources = json.loads(sources_file.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    # canada.ca stalls HTTP/2 and IPv6 connections from some networks: force HTTP/1.1 over IPv4.
    transport = httpx.HTTPTransport(local_address="0.0.0.0", retries=2)
    headers = {"User-Agent": "TaxBuddy-capstone-ingest/1.0 (educational project)"}
    with httpx.Client(transport=transport, headers=headers, timeout=30, follow_redirects=True) as client:
        for source in sources:
            try:
                sections = parse_sections(fetch(source["url"], client))
            except httpx.HTTPError as exc:
                log.error("failed to fetch %s: %s", source["url"], exc)
                failures += 1
                continue
            if not sections:
                log.error("no content found in %s", source["url"])
                failures += 1
                continue
            document = {**source, "retrieved_on": date.today().isoformat(), "sections": sections}
            path = out_dir / f"{source['id']}.json"
            path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            log.info("saved %s (%d sections)", path.name, len(sections))
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources", type=Path, default=SOURCES_FILE)
    parser.add_argument("--out", type=Path, default=DOCS_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return 1 if ingest(args.sources, args.out) else 0


if __name__ == "__main__":
    sys.exit(main())

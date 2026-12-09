"""Load versioned prompt files from the repository's prompts/ folder."""

from __future__ import annotations

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


def load_prompt(name: str, directory: Path = PROMPTS_DIR) -> str:
    """Read ``prompts/<name>.md``, e.g. ``load_prompt("router.v3")``.

    Raises:
        FileNotFoundError: if no such prompt file exists.
    """
    if not re.fullmatch(r"[a-z_]+\.v\d+", name):
        raise ValueError(f"prompt names look like 'router.v3', got {name!r}")
    return (directory / f"{name}.md").read_text(encoding="utf-8")


def render(template: str, **values: str) -> str:
    """Replace ``{{key}}`` placeholders. Unknown placeholders are left as they are."""
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template

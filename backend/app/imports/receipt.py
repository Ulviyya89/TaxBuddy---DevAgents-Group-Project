"""Read a receipt photo into a draft transaction the user checks before saving.

A vision model (``VISION_MODEL``, e.g. Muse Ember) only *reads* the printed date, merchant
and total, with ``prompts/receipt_extract.vN.md``. Python checks each value, and the user
confirms or edits the draft; nothing is stored from the photo itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.agent.prompts import load_prompt, render
from app.llm.client import LLMError, VisionClient

from .csv_import import parse_money

MAX_IMAGE_BYTES = 5_000_000
MAX_TOTAL = Decimal("99999.99")
MAX_MERCHANT_CHARS = 120
RECEIPT_PROMPT = "receipt_extract.v1"


class ReceiptError(ValueError):
    """The receipt could not be read; the message can be shown to the user."""


class ReceiptUnavailable(ReceiptError):
    """The vision model could not be reached or replied with something other than JSON."""


@dataclass(frozen=True)
class ReceiptDraft:
    """What the model read. ``date`` or ``merchant`` is ``None`` when it couldn't be read
    with confidence; the user fills it in. ``total`` is the positive amount paid."""

    date: date | None
    merchant: str | None
    total: Decimal


def image_type(data: bytes) -> str | None:
    """The MIME type of a JPEG, PNG or WebP file, judged by its first bytes; else ``None``."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _date(raw: object, today: date) -> date | None:
    try:
        value = date.fromisoformat(str(raw))
    except ValueError:
        return None
    return value if value <= today else None


def read_receipt(
    client: VisionClient, image: bytes, today: date, prompt: str = RECEIPT_PROMPT
) -> ReceiptDraft:
    """Ask the vision model to read ``image`` and check its reply.

    Raises:
        ReceiptUnavailable: the model could not be reached.
        ReceiptError: the file isn't a JPEG/PNG/WebP, or no believable total (more
            than 0, at most 99,999.99) could be read.
    """
    mime = image_type(image)
    if mime is None:
        raise ReceiptError("upload a JPEG, PNG or WebP photo of the receipt")
    system = render(load_prompt(prompt), today=today.isoformat())
    try:
        reply = client.complete_json(system, "Read this receipt.", images=[(mime, image)])
    except LLMError:
        raise ReceiptUnavailable("receipt scanning is unavailable right now; try again in a moment") from None

    try:
        total = parse_money(str(reply.get("total") or "")) if reply.get("readable") is True else None
    except ValueError:
        total = None
    if total is None:
        raise ReceiptError("couldn't read a total on this receipt; try a sharper, flatter photo")
    if not Decimal("0") < total <= MAX_TOTAL:
        raise ReceiptError(f"the total read from this receipt ({total}) doesn't look like a purchase")
    merchant = " ".join(str(reply.get("merchant") or "").split())[:MAX_MERCHANT_CHARS] or None
    return ReceiptDraft(date=_date(reply.get("date"), today), merchant=merchant, total=total)

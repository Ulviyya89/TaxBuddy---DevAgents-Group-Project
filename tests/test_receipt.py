"""Reading a receipt photo into a draft transaction, and the two endpoints that use it."""

from datetime import date
from decimal import Decimal

import pytest

from app.imports.receipt import ReceiptError, ReceiptUnavailable, image_type, read_receipt
from app.llm.client import LLMError
from tests.conftest import ScriptedLLM

TODAY = date(2026, 12, 7)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 32
UNREADABLE = {"readable": False, "date": None, "merchant": None, "total": None}


def _reply(date="2026-12-05", merchant="Shop", total="9.99") -> dict:
    return {"readable": True, "date": date, "merchant": merchant, "total": total}


def test_a_readable_receipt_becomes_a_draft_with_exact_cents():
    llm = ScriptedLLM(_reply(merchant="Maple Grocer", total="$1,050.40"))
    draft = read_receipt(llm, PNG, today=TODAY)
    assert (draft.date, draft.merchant) == (date(2026, 12, 5), "Maple Grocer")
    assert draft.total == Decimal("1050.40")
    assert llm.images[0] == [("image/png", PNG)]


def test_an_unreadable_receipt_is_refused():
    with pytest.raises(ReceiptError, match="couldn't read a total"):
        read_receipt(ScriptedLLM(UNREADABLE), PNG, today=TODAY)


@pytest.mark.parametrize("total", ["0", "-12.00", "lots", "100000.00"])
def test_a_total_that_is_not_a_believable_purchase_is_refused(total):
    llm = ScriptedLLM(_reply(total=total))
    with pytest.raises(ReceiptError):
        read_receipt(llm, PNG, today=TODAY)


@pytest.mark.parametrize("raw", ["2026-12-25", "05/12/2026", None])
def test_a_future_or_unclear_date_is_left_for_the_user(raw):
    llm = ScriptedLLM(_reply(date=raw, merchant="  Shop  "))
    draft = read_receipt(llm, PNG, today=TODAY)
    assert draft.date is None and draft.merchant == "Shop"


def test_a_model_failure_is_reported_as_unavailable():
    with pytest.raises(ReceiptUnavailable):
        read_receipt(ScriptedLLM(LLMError("down")), PNG, today=TODAY)


def test_image_type_comes_from_the_bytes_not_the_file_name():
    assert image_type(PNG) == "image/png"
    assert image_type(JPEG) == "image/jpeg"
    assert image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert image_type(b"date,amount\n") is None


# --- endpoints ---------------------------------------------------------------------------


@pytest.fixture
def account_id(api) -> int:
    account = {"name": "Everyday", "kind": "chequing", "institution": "Demo Bank", "balance": "100.00"}
    response = api.post("/accounts", json=account)
    return response.json()["id"]


def _use_vision(llm):
    from app.main import app
    from app.services import get_vision_client

    app.dependency_overrides[get_vision_client] = lambda: llm


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    from app.main import app

    app.dependency_overrides.clear()


def test_scanning_without_a_vision_model_explains_that_it_is_off(api):
    _use_vision(None)
    response = api.post("/transactions/receipt", files={"file": ("r.png", PNG, "image/png")})
    assert response.status_code == 503
    assert "VISION_MODEL" in response.json()["detail"]


def test_scanning_rejects_a_file_that_is_not_an_image(api):
    _use_vision(ScriptedLLM())
    response = api.post("/transactions/receipt", files={"file": ("r.png", b"date,amount\n", "image/png")})
    assert response.status_code == 415


def test_scanning_returns_a_spending_draft_with_a_suggested_category(api):
    _use_vision(ScriptedLLM(_reply(merchant="Metro", total="50.00")))
    response = api.post("/transactions/receipt", files={"file": ("r.jpg", JPEG, "image/jpeg")})
    assert response.status_code == 200
    body = response.json()
    assert body["date"] == "2026-12-05"
    assert body["description"] == "Metro"
    assert body["amount"] == "-50.00"
    assert "category" in body and isinstance(body["needs_review"], bool)


def test_a_vision_model_outage_is_a_503(api):
    _use_vision(ScriptedLLM(LLMError("down")))
    response = api.post("/transactions/receipt", files={"file": ("r.jpg", JPEG, "image/jpeg")})
    assert response.status_code == 503


def test_an_unreadable_scan_is_a_422(api):
    _use_vision(ScriptedLLM(UNREADABLE))
    response = api.post("/transactions/receipt", files={"file": ("r.jpg", JPEG, "image/jpeg")})
    assert response.status_code == 422


def test_a_confirmed_transaction_is_saved_once(api, account_id):
    body = {
        "account_id": account_id,
        "date": "2026-12-05",
        "description": "Metro",
        "amount": "-50.00",
        "category": "Groceries",
    }
    first = api.post("/transactions", json=body)
    assert first.status_code == 201
    saved = first.json()
    assert (saved["amount"], saved["category"], saved["category_source"], saved["needs_review"]) == (
        "-50.00",
        "Groceries",
        "user",
        False,
    )
    assert api.post("/transactions", json=body).status_code == 409


def test_saving_checks_the_account_and_category(api, account_id):
    base = {"date": "2026-12-05", "description": "Metro", "amount": "-50.00", "category": "Groceries"}
    assert api.post("/transactions", json={**base, "account_id": 999}).status_code == 404
    for bad in ({"category": "Nope"}, {"amount": "0"}, {"description": "  "}):
        assert api.post("/transactions", json={**base, "account_id": account_id, **bad}).status_code == 422

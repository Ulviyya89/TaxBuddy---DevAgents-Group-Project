"""Transactions: list and filter, add one, correct a category, delete, import a bank CSV,
and scan a receipt photo into a draft."""

from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth import current_profile
from app.categories import CATEGORIES
from app.db.database import get_session
from app.db.models import Account, CategoryCorrection, ImportBatch, Profile, TransactionRecord
from app.db.source import owned_by
from app.finance import TransactionSource
from app.imports.csv_import import (
    MAX_BYTES,
    Categorizer,
    CsvFileError,
    fingerprint,
    import_rows,
    parse_bank_csv,
)
from app.imports.receipt import MAX_IMAGE_BYTES, ReceiptError, ReceiptUnavailable, image_type, read_receipt
from app.jobs.alerts import generate_alerts
from app.llm.client import VisionClient
from app.services import get_categorizer, get_transaction_source, get_vision_client

from .schemas import (
    ImportBatchOut,
    ImportReportOut,
    ReceiptDraftOut,
    TransactionIn,
    TransactionOut,
    TransactionPage,
    TransactionPatch,
)

router = APIRouter(tags=["transactions"])
log = logging.getLogger(__name__)


def transaction_out(record: TransactionRecord) -> TransactionOut:
    return TransactionOut(
        id=record.id,
        account_id=record.account_id,
        account_name=record.account.name,
        date=record.date,
        description=record.description,
        amount=record.amount,
        category=record.category,
        category_source=record.category_source,
        confidence=record.confidence,
        needs_review=record.needs_review,
    )


def _owned_transaction(session: Session, transaction_id: int, profile: Profile) -> TransactionRecord:
    """The transaction if it is in one of the profile's accounts, else 404."""
    record = session.get(TransactionRecord, transaction_id)
    if record is None or record.account.profile_id != profile.id:
        raise HTTPException(status_code=404, detail=f"transaction {transaction_id} not found")
    return record


def _owned_account(session: Session, account_id: int, profile: Profile) -> Account:
    """The account if it belongs to the profile, else 404."""
    account = session.get(Account, account_id)
    if account is None or account.profile_id != profile.id:
        raise HTTPException(status_code=404, detail=f"account {account_id} not found")
    return account


@router.get("/transactions", response_model=TransactionPage)
def list_transactions(
    start: date | None = None,
    end: date | None = None,
    category: str | None = None,
    account_id: int | None = None,
    needs_review: bool | None = None,
    q: str | None = Query(default=None, max_length=100, description="Search descriptions"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    profile: Profile = Depends(current_profile),
):
    """Newest first. ``category=Uncategorized`` finds rows without a category."""
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="start must be on or before end")
    filters = [owned_by(profile.id)]
    if start:
        filters.append(TransactionRecord.date >= start)
    if end:
        filters.append(TransactionRecord.date <= end)
    if category:
        if category.casefold() == "uncategorized":
            filters.append(
                or_(
                    TransactionRecord.category.is_(None),
                    TransactionRecord.category == "",
                    TransactionRecord.needs_review.is_(True),
                )
            )
        else:
            filters.append(func.lower(TransactionRecord.category) == category.casefold())
            if needs_review is None:
                filters.append(TransactionRecord.needs_review.is_(False))
    if account_id is not None:
        filters.append(TransactionRecord.account_id == account_id)
    if needs_review is not None:
        filters.append(TransactionRecord.needs_review.is_(needs_review))
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        filters.append(TransactionRecord.description.ilike(f"%{escaped}%", escape="\\"))

    total = session.scalar(select(func.count()).select_from(TransactionRecord).where(*filters)) or 0
    rows = session.scalars(
        select(TransactionRecord)
        .where(*filters)
        .order_by(TransactionRecord.date.desc(), TransactionRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return TransactionPage(items=[transaction_out(r) for r in rows], total=total)


@router.get("/categories", response_model=list[str])
def list_categories():
    """The categories a user can assign (the classifier predicts the same set)."""
    return list(CATEGORIES)


@router.patch("/transactions/{transaction_id}", response_model=TransactionOut)
def correct_category(
    transaction_id: int,
    patch: TransactionPatch,
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    """Confirm or correct a category. Corrections are kept to retrain the classifier."""
    record = _owned_transaction(session, transaction_id, profile)
    if record.category != patch.category:
        session.add(
            CategoryCorrection(
                transaction_id=record.id,
                description=record.description,
                previous_category=record.category,
                previous_source=record.category_source,
                previous_confidence=record.confidence,
                new_category=patch.category,
            )
        )
    record.category, record.category_source, record.needs_review = patch.category, "user", False
    session.commit()
    generate_alerts(session, profile, source.list_transactions())
    return transaction_out(record)


@router.delete("/transactions/{transaction_id}", status_code=204)
def delete_transaction(
    transaction_id: int,
    session: Session = Depends(get_session),
    source: TransactionSource = Depends(get_transaction_source),
    profile: Profile = Depends(current_profile),
):
    session.delete(_owned_transaction(session, transaction_id, profile))
    session.commit()
    generate_alerts(session, profile, source.list_transactions())
    return Response(status_code=204)


@router.post("/transactions", response_model=TransactionOut, status_code=201)
def add_transaction(
    body: TransactionIn, session: Session = Depends(get_session), profile: Profile = Depends(current_profile)
):
    """Save one transaction the user entered or confirmed, such as a scanned receipt.

    409 if the same date, amount and description is already stored in that account.
    """
    account = _owned_account(session, body.account_id, profile)
    row_print = fingerprint(body.date, body.amount, body.description, 0)
    exists = session.scalar(
        select(TransactionRecord.id).where(
            TransactionRecord.account_id == account.id, TransactionRecord.fingerprint == row_print
        )
    )
    if exists is not None:
        raise HTTPException(status_code=409, detail="this transaction is already saved in that account")
    record = TransactionRecord(
        account_id=account.id,
        date=body.date,
        description=body.description,
        amount=body.amount,
        category=body.category,
        category_source="user",
        needs_review=False,
        fingerprint=row_print,
    )
    session.add(record)
    session.commit()
    log.info("added transaction %d to account %d", record.id, account.id)
    return transaction_out(record)


@router.post("/transactions/receipt", response_model=ReceiptDraftOut, dependencies=[Depends(current_profile)])
async def scan_receipt(
    file: UploadFile = File(..., description="A JPEG, PNG or WebP photo of a receipt, up to 5 MB"),
    vision: VisionClient | None = Depends(get_vision_client),
    categorizer: Categorizer = Depends(get_categorizer),
):
    """Read a receipt photo into a draft spending transaction. Nothing is saved: the user
    checks the draft and saves it with ``POST /transactions``. The photo is sent to the
    vision model in ``VISION_MODEL`` and not stored."""
    if vision is None:
        raise HTTPException(
            status_code=503,
            detail="receipt scanning is off; set VISION_MODEL (for example muse-ember-1.0) in .env",
        )
    image = await file.read(MAX_IMAGE_BYTES + 1)
    if len(image) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="the photo is larger than 5 MB; take a smaller one")
    if image_type(image) is None:
        raise HTTPException(status_code=415, detail="upload a JPEG, PNG or WebP photo of the receipt")
    try:
        draft = read_receipt(vision, image, today=date.today())
    except ReceiptUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except ReceiptError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    amount = -draft.total
    guess = categorizer.categorize(draft.merchant or "", amount) if draft.merchant else None
    log.info("receipt read by %s: date=%s total=%s", vision.model, draft.date, draft.total)
    return ReceiptDraftOut(
        date=draft.date,
        description=draft.merchant,
        amount=amount,
        category=guess.category if guess else None,
        confidence=guess.confidence if guess else None,
        needs_review=guess.needs_review if guess else True,
        model=vision.model,
    )


@router.post("/transactions/import", response_model=ImportReportOut, status_code=201)
async def import_csv(
    file: UploadFile = File(..., description="A bank CSV export"),
    account_id: int = Form(...),
    session: Session = Depends(get_session),
    categorizer: Categorizer = Depends(get_categorizer),
    profile: Profile = Depends(current_profile),
):
    """Import a bank CSV into an account.

    Bad rows are reported by line and skipped; rows already imported are counted as
    duplicates and skipped; rows the classifier is unsure about are flagged for review.
    """
    account = _owned_account(session, account_id, profile)
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith((".csv", ".txt")):
        raise HTTPException(status_code=415, detail="upload a .csv file exported from your bank")
    content = await file.read(MAX_BYTES + 1)
    try:
        parsed = parse_bank_csv(content)
    except CsvFileError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if not parsed.rows and parsed.errors:
        first = parsed.errors[0]
        raise HTTPException(
            status_code=422,
            detail=f"no row could be read; line {first.line}: {first.message}",
        )
    report = import_rows(session, account, parsed, filename, categorizer)
    log.info(
        "import %s into account %d: %d imported, %d duplicate, %d error, %d to review",
        filename,
        account.id,
        report.imported,
        report.duplicates,
        len(report.errors),
        report.needs_review,
    )
    return ImportReportOut.from_report(report)


@router.get("/imports", response_model=list[ImportBatchOut])
def list_imports(session: Session = Depends(get_session), profile: Profile = Depends(current_profile)):
    """Past CSV imports into the profile's accounts, newest first."""
    accounts = select(Account.id).where(Account.profile_id == profile.id)
    query = select(ImportBatch).where(ImportBatch.account_id.in_(accounts))
    return session.scalars(query.order_by(ImportBatch.id.desc()).limit(50)).all()

"""Request and response models for the CRUD API. Money is a ``Decimal`` sent as a string."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.categories import CATEGORIES
from app.finance.models import CENT

_cents = AfterValidator(lambda value: value.quantize(CENT))  # "1200" -> 1200.00
Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2), _cents]
NonNegative = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2), _cents]
Positive = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2), _cents]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
AccountKind = Literal["chequing", "savings", "gic", "credit"]


def _known_category(value: str) -> str:
    match = next((c for c in CATEGORIES if c.casefold() == value.casefold()), None)
    if match is None:
        raise ValueError(f"unknown category; choose one of: {', '.join(CATEGORIES)}")
    return match


def _forbid_nulls(model: BaseModel, fields: tuple[str, ...]) -> None:
    for name in fields:
        if name in model.model_fields_set and getattr(model, name) is None:
            raise ValueError(f"{name.replace('_', ' ')} cannot be empty")


class Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- profile ----------------------------------------------------------------------------


class ProfileOut(Orm):
    display_name: str
    province: str
    onboarded: bool


# --- sign-in -----------------------------------------------------------------------------

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]


class SignUpIn(BaseModel):
    email: Email = Field(examples=["alex@example.com"])
    password: str = Field(min_length=8, max_length=128, description="8 to 128 characters")


class SignInIn(BaseModel):
    email: Email
    password: str = Field(min_length=1, max_length=128)


class MeOut(BaseModel):
    email: str
    profile: ProfileOut


class ProfilePatch(BaseModel):
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    onboarded: bool | None = None


# --- accounts ---------------------------------------------------------------------------


CREDIT_OWED_NEGATIVE = "enter the amount owed on a credit card as a positive number"


class AccountIn(BaseModel):
    name: Name
    kind: AccountKind
    institution: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    balance: Money = Decimal("0")
    interest_rate: float | None = Field(default=None, ge=0, le=100)
    maturity_date: date | None = None

    @model_validator(mode="after")
    def _maturity_only_for_gic(self) -> AccountIn:
        if self.maturity_date and self.kind != "gic":
            raise ValueError("only a GIC has a maturity date")
        if self.kind == "credit" and self.balance < 0:
            raise ValueError(CREDIT_OWED_NEGATIVE)
        return self


class AccountPatch(BaseModel):
    name: Name | None = None
    institution: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    balance: Money | None = None
    interest_rate: float | None = Field(default=None, ge=0, le=100)
    maturity_date: date | None = None

    @model_validator(mode="after")
    def _non_nullable(self) -> AccountPatch:
        _forbid_nulls(self, ("name", "institution", "balance"))
        return self


class AccountOut(Orm):
    id: int
    name: str
    kind: str
    institution: str
    balance: Decimal
    interest_rate: float | None
    maturity_date: date | None


class NetWorthOut(BaseModel):
    net_worth: Decimal
    accounts: int


# --- transactions -----------------------------------------------------------------------


class TransactionOut(Orm):
    id: int
    account_id: int
    account_name: str
    date: date
    description: str
    amount: Decimal
    category: str | None
    category_source: str
    confidence: float | None
    needs_review: bool


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int


class TransactionPatch(BaseModel):
    """Confirm or correct a category. The user's choice is final: it clears the review flag."""

    category: Category

    @field_validator("category")
    @classmethod
    def _known(cls, value: str) -> str:
        return _known_category(value)


class TransactionIn(BaseModel):
    """One transaction the user entered or confirmed (e.g. from a scanned receipt).
    Spending is negative. The category is the user's choice, so it needs no review."""

    account_id: int
    date: date
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    amount: Money
    category: Category

    @field_validator("amount")
    @classmethod
    def _not_zero(cls, value: Decimal) -> Decimal:
        if value == 0:
            raise ValueError("the amount can't be zero")
        return value

    @field_validator("category")
    @classmethod
    def _known(cls, value: str) -> str:
        return _known_category(value)


class ReceiptDraftOut(BaseModel):
    """What was read from a receipt photo, for the user to check. ``amount`` is negative
    (spending); ``date``/``description`` are null when they couldn't be read."""

    date: date | None
    description: str | None
    amount: Decimal
    category: str | None
    confidence: float | None
    needs_review: bool  # the classifier is unsure: the user should choose, not just confirm
    model: str


class RowErrorOut(BaseModel):
    line: int
    message: str


class ImportReportOut(BaseModel):
    batch_id: int
    filename: str
    rows_total: int
    imported: int
    duplicates: int
    needs_review: int
    errors: list[RowErrorOut]
    date_format: str
    columns: dict[str, str]

    @classmethod
    def from_report(cls, report) -> ImportReportOut:
        """Build from an ``app.imports.csv_import.ImportReport``."""
        fields = {k: v for k, v in report.__dict__.items() if k != "errors"}
        return cls(**fields, errors=[RowErrorOut(line=e.line, message=e.message) for e in report.errors])


class ImportBatchOut(Orm):
    id: int
    account_id: int
    filename: str
    rows_total: int
    rows_imported: int
    rows_duplicate: int
    rows_error: int
    created_at: datetime


# --- paycheques -------------------------------------------------------------------------


class PaychequeIn(BaseModel):
    """A pay stub. Leave ``net`` out to have it computed as gross minus deductions."""

    employer: Name
    pay_date: date
    gross: Positive
    income_tax: NonNegative = Decimal("0")
    cpp: NonNegative = Decimal("0")
    ei: NonNegative = Decimal("0")
    other_deductions: NonNegative = Decimal("0")
    net: NonNegative | None = None

    @model_validator(mode="after")
    def _net_matches(self) -> PaychequeIn:
        expected = self.gross - self.income_tax - self.cpp - self.ei - self.other_deductions
        if expected < 0:
            raise ValueError("deductions add up to more than gross pay")
        if self.net is None:
            self.net = expected
        elif abs(self.net - expected) > Decimal("0.01"):
            raise ValueError(f"net pay should be gross minus deductions, CAD {expected:.2f}; check the stub")
        return self


class PaychequeOut(Orm):
    id: int
    employer: str
    pay_date: date
    gross: Decimal
    income_tax: Decimal
    cpp: Decimal
    ei: Decimal
    other_deductions: Decimal
    net: Decimal


class DeductionLine(BaseModel):
    name: str
    amount: Decimal
    share_of_gross: float


class PaychequeSummary(BaseModel):
    year: int
    count: int
    gross: Decimal
    net: Decimal
    deductions: list[DeductionLine]
    take_home_share: float


# --- goals and budgets ------------------------------------------------------------------


class GoalIn(BaseModel):
    name: Name
    target_amount: Positive
    saved_amount: NonNegative = Decimal("0")
    target_date: date | None = None


class GoalPatch(BaseModel):
    name: Name | None = None
    target_amount: Positive | None = None
    saved_amount: NonNegative | None = None
    target_date: date | None = None

    @model_validator(mode="after")
    def _non_nullable(self) -> GoalPatch:
        _forbid_nulls(self, ("name", "target_amount", "saved_amount"))
        return self


class GoalOut(Orm):
    id: int
    name: str
    target_amount: Decimal
    saved_amount: Decimal
    target_date: date | None
    progress: float
    remaining: Decimal
    months_left: int | None
    monthly_needed: Decimal | None


class BudgetIn(BaseModel):
    category: Category
    monthly_limit: Positive

    @field_validator("category")
    @classmethod
    def _known(cls, value: str) -> str:
        return _known_category(value)


class BudgetOut(BaseModel):
    category: str
    monthly_limit: Decimal
    spent_this_month: Decimal
    share_used: float


# --- alerts, dashboard, status ----------------------------------------------------------


class AlertOut(Orm):
    id: int
    kind: str
    severity: str
    title: str
    message: str
    due_date: date | None
    read_at: datetime | None
    created_at: datetime


class AlertPatch(BaseModel):
    read: bool

"""TaxBuddy's database schema (SQLAlchemy 2 ORM).

Each user account owns one profile, and every row of personal data belongs to a
profile. Money columns are stored as integer cents
(``*_cents``) and read back as ``Decimal`` CAD, so PostgreSQL and SQLite behave the same.
Document chunks for the Tax Learning Centre live in a pgvector table managed by
``app.rag.store.PgVectorStore``, not here.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

CENT = Decimal("0.01")

ACCOUNT_KINDS = ("chequing", "savings", "gic", "credit")
CATEGORY_SOURCES = ("import", "model", "user")
ALERT_KINDS = ("budget", "subscription", "gic_maturity")
SEVERITIES = ("info", "warning", "critical")


class Cents(TypeDecorator):
    """A ``Decimal`` CAD amount stored as an integer number of cents."""

    impl = BigInteger
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return int((Decimal(value) / CENT).quantize(Decimal(1), rounding=ROUND_HALF_UP))

    def process_result_value(self, value, dialect):
        return None if value is None else (Decimal(value) * CENT).quantize(CENT)


class Base(DeclarativeBase):
    pass


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80), default="")
    province: Mapped[str] = mapped_column(String(2), default="ON")
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    """A person who signs in with an email and password. Owns exactly one profile."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)  # stored lower-cased
    password_hash: Mapped[str] = mapped_column(String(200))  # see app.auth.passwords
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    profile: Mapped[Profile] = relationship()


class AuthSession(Base):
    """A signed-in browser. Only the SHA-256 of the cookie's token is stored, so a copy of
    the database can't be used to sign in."""

    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship()


class Account(Base):
    """A chequing, savings, GIC or credit account and its recorded balance."""

    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("profile_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    kind: Mapped[str] = mapped_column(String(10))  # one of ACCOUNT_KINDS
    institution: Mapped[str] = mapped_column(String(60), default="")
    balance: Mapped[Decimal] = mapped_column("balance_cents", Cents, default=Decimal("0"))
    interest_rate: Mapped[float | None] = mapped_column(Float, nullable=True)  # percent per year
    maturity_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # GICs only
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ImportBatch(Base):
    """One uploaded bank CSV and what happened to its rows."""

    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_imported: Mapped[int] = mapped_column(Integer, default=0)
    rows_duplicate: Mapped[int] = mapped_column(Integer, default=0)
    rows_error: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TransactionRecord(Base):
    """A stored transaction. ``amount`` is signed: negative is money out.

    ``fingerprint`` identifies the same bank row across imports, so re-importing a
    statement skips rows already stored (unique per account).
    """

    __tablename__ = "transactions"
    __table_args__ = (UniqueConstraint("account_id", "fingerprint"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    description: Mapped[str] = mapped_column(String(255))
    amount: Mapped[Decimal] = mapped_column("amount_cents", Cents)
    category: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    category_source: Mapped[str] = mapped_column(String(10), default="import")  # CATEGORY_SOURCES
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)  # model's, 0–1
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    import_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    account: Mapped[Account] = relationship(lazy="joined")


class CategoryCorrection(Base):
    """A user's fix to a transaction's category; training data for the next model."""

    __tablename__ = "category_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"))
    description: Mapped[str] = mapped_column(String(255))
    previous_category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    previous_source: Mapped[str] = mapped_column(String(10))
    previous_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    new_category: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Paycheque(Base):
    """One pay stub: gross pay, deductions at source, and net pay."""

    __tablename__ = "paycheques"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    employer: Mapped[str] = mapped_column(String(80))
    pay_date: Mapped[date] = mapped_column(Date, index=True)
    gross: Mapped[Decimal] = mapped_column("gross_cents", Cents)
    income_tax: Mapped[Decimal] = mapped_column("income_tax_cents", Cents)
    cpp: Mapped[Decimal] = mapped_column("cpp_cents", Cents)
    ei: Mapped[Decimal] = mapped_column("ei_cents", Cents)
    other_deductions: Mapped[Decimal] = mapped_column("other_deductions_cents", Cents, default=Decimal("0"))
    net: Mapped[Decimal] = mapped_column("net_cents", Cents)


class Goal(Base):
    """A savings goal and how much is set aside for it."""

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    target_amount: Mapped[Decimal] = mapped_column("target_cents", Cents)
    saved_amount: Mapped[Decimal] = mapped_column("saved_cents", Cents, default=Decimal("0"))
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class Budget(Base):
    """A monthly spending limit for one category."""

    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("profile_id", "category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(40))
    monthly_limit: Mapped[Decimal] = mapped_column("monthly_limit_cents", Cents)


class Alert(Base):
    """A budget, subscription or GIC-maturity alert written by the scheduled job.

    ``dedupe_key`` makes the job idempotent: the same alert is never written twice.
    """

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # one of ALERT_KINDS
    severity: Mapped[str] = mapped_column(String(10))  # one of SEVERITIES
    title: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(Text)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(160), unique=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AgentLog(Base):
    """One Ask Buddy / Tax Centre question: which tool ran, why, and how it went."""

    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    question: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12))
    tool: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    explanation_source: Mapped[str] = mapped_column(String(10))
    prompt_version: Mapped[str] = mapped_column(String(40))
    source_count: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

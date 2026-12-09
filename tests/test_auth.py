"""User accounts: sign-up, sign-in, sessions, and each user seeing only their own data."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api import auth_routes
from app.auth import LoginLimiter, hash_password, verify_password
from app.auth.deps import SESSION_COOKIE

from .conftest import TEST_PASSWORD, ScriptedLLM, sign_up


@pytest.fixture(autouse=True)
def fresh_limiter():
    auth_routes.limiter = LoginLimiter()
    yield


@pytest.fixture
def other_api():
    """A second browser, signed in as a different user."""
    from app.main import app

    with TestClient(app) as client:
        sign_up(client, email="sam@example.com")
        yield client


def sign_in(client, email="alex@example.com", password=TEST_PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


# --- passwords ----------------------------------------------------------------------------


def test_password_hash_is_salted_and_verifies():
    first, second = hash_password("pa55word!"), hash_password("pa55word!")
    assert first.startswith("scrypt$") and first != second and "pa55word" not in first
    assert verify_password("pa55word!", first)
    assert not verify_password("pa55word?", first)
    assert not verify_password("pa55word!", "not a hash")


# --- sign-up, sign-in, sign-out ----------------------------------------------------------------


def test_sign_up_signs_in_with_a_new_empty_profile(anonymous_api, db_session):
    from app.db.models import User

    response = anonymous_api.post(
        "/auth/register", json={"email": "  Alex@Example.COM ", "password": TEST_PASSWORD}
    )
    assert response.status_code == 201
    assert response.json() == {
        "email": "alex@example.com",
        "profile": {"display_name": "", "province": "ON", "onboarded": False},
    }
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert anonymous_api.get("/auth/me").json()["email"] == "alex@example.com"
    stored = db_session.query(User).one()
    assert stored.password_hash != TEST_PASSWORD and verify_password(TEST_PASSWORD, stored.password_hash)


def test_sign_up_rejects_a_taken_email_bad_email_and_short_password(api):
    taken = api.post("/auth/register", json={"email": "ALEX@example.com", "password": TEST_PASSWORD})
    assert taken.status_code == 409 and "already exists" in taken.json()["detail"]
    assert (
        api.post("/auth/register", json={"email": "not-an-email", "password": TEST_PASSWORD}).status_code
        == 422
    )
    assert (
        api.post("/auth/register", json={"email": "new@example.com", "password": "short"}).status_code == 422
    )


def test_wrong_password_and_unknown_email_get_the_same_answer(api):
    api.post("/auth/logout")
    wrong_password = sign_in(api, password="not the password")
    unknown_email = sign_in(api, email="nobody@example.com")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json() == {"detail": "Email or password is incorrect."}
    assert api.get("/auth/me").status_code == 401


def test_sign_out_ends_the_session_for_good(api):
    token = api.cookies.get(SESSION_COOKIE)
    assert api.post("/auth/logout").status_code == 204
    assert api.get("/auth/me").status_code == 401
    api.cookies.set(SESSION_COOKIE, token)  # replaying the old cookie doesn't work either
    assert api.get("/auth/me").status_code == 401
    assert sign_in(api).status_code == 200
    assert api.get("/auth/me").status_code == 200


def test_an_expired_session_is_refused(api, db_session):
    from app.db.models import AuthSession

    session_row = db_session.query(AuthSession).one()
    session_row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()
    assert api.get("/auth/me").status_code == 401


def test_sign_in_pauses_after_five_failures_for_that_email(api):
    api.post("/auth/logout")
    for _ in range(5):
        assert sign_in(api, password="wrong").status_code == 401
    blocked = sign_in(api)  # even the right password waits
    assert blocked.status_code == 429 and "15 minutes" in blocked.json()["detail"]
    assert sign_in(api, email="someone@example.com").status_code == 401  # other emails unaffected


def test_limiter_forgets_failures_after_the_window():
    now = [0.0]
    limiter = LoginLimiter(attempts=2, window=60, clock=lambda: now[0])
    limiter.failed("a@example.com")
    limiter.failed("a@example.com")
    assert limiter.blocked("a@example.com")
    now[0] = 61
    assert not limiter.blocked("a@example.com")


# --- every data route needs a session --------------------------------------------------------

DATA_ROUTES = [
    ("get", "/profile"),
    ("get", "/accounts"),
    ("get", "/transactions"),
    ("get", "/imports"),
    ("get", "/paycheques"),
    ("get", "/goals"),
    ("get", "/budgets"),
    ("get", "/alerts"),
    ("get", "/dashboard"),
    ("get", "/analytics/summary"),
    ("get", "/analytics/monthly"),
    ("post", "/demo/reset"),
    ("post", "/demo/seed"),
    ("post", "/alerts/run"),
]


@pytest.mark.parametrize(("method", "path"), DATA_ROUTES)
def test_data_routes_answer_401_without_a_session(anonymous_api, method, path):
    response = getattr(anonymous_api, method)(path)
    assert response.status_code == 401
    assert response.json() == {"detail": "Please sign in to continue."}


def test_ask_buddy_needs_a_session(anonymous_api):
    assert anonymous_api.post("/agent/ask", json={"question": "How much did I spend?"}).status_code == 401


def test_public_routes_stay_open(anonymous_api):
    assert anonymous_api.get("/health").status_code == 200
    assert anonymous_api.get("/categories").status_code == 200


# --- each user sees only their own data -------------------------------------------------------


def _fill(api) -> dict[str, int]:
    """Give the signed-in user one of each kind of row; return their ids."""
    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing", "balance": "100.00"}).json()
    transaction = api.post(
        "/transactions",
        json={
            "account_id": account["id"],
            "date": "2026-11-03",
            "description": "Demo Fresh Market",
            "amount": "-50.00",
            "category": "Groceries",
        },
    ).json()
    goal = api.post("/goals", json={"name": "Emergency fund", "target_amount": "500.00"}).json()
    paycheque = api.post(
        "/paycheques",
        json={
            "employer": "Demo Cafe",
            "pay_date": "2026-11-15",
            "gross": "1000.00",
            "income_tax": "100.00",
            "cpp": "50.00",
            "ei": "16.00",
            "other_deductions": "0.00",
            "net": "834.00",
        },
    ).json()
    return {
        "account": account["id"],
        "transaction": transaction["id"],
        "goal": goal["id"],
        "paycheque": paycheque["id"],
    }


def test_a_second_user_sees_none_of_the_first_users_data(api, other_api):
    _fill(api)
    assert other_api.get("/accounts").json() == []
    assert other_api.get("/transactions").json() == {"items": [], "total": 0}
    assert other_api.get("/goals").json() == []
    assert other_api.get("/paycheques").json() == []
    assert other_api.get("/analytics/summary").json()["spending"] == "0.00"
    assert other_api.get("/dashboard").json()["balances"]["accounts"] == []
    # the first user still sees everything
    assert api.get("/transactions").json()["total"] == 1
    assert api.get("/analytics/summary").json()["spending"] == "50.00"


def test_a_second_user_cannot_change_or_delete_the_first_users_rows(api, other_api):
    ids = _fill(api)
    attempts = [
        other_api.patch(f"/accounts/{ids['account']}", json={"name": "Mine now"}),
        other_api.delete(f"/accounts/{ids['account']}"),
        other_api.patch(f"/transactions/{ids['transaction']}", json={"category": "Dining"}),
        other_api.delete(f"/transactions/{ids['transaction']}"),
        other_api.patch(f"/goals/{ids['goal']}", json={"name": "Mine now"}),
        other_api.delete(f"/goals/{ids['goal']}"),
        other_api.delete(f"/paycheques/{ids['paycheque']}"),
        other_api.post(
            "/transactions",
            json={
                "account_id": ids["account"],
                "date": "2026-11-04",
                "description": "Sneaky",
                "amount": "-1.00",
                "category": "Groceries",
            },
        ),
        other_api.post(
            "/transactions/import",
            data={"account_id": str(ids["account"])},
            files={
                "file": ("nov.csv", b"Date,Description,Amount\n2026-11-05,Demo Bus Fare,-10.00\n", "text/csv")
            },
        ),
    ]
    assert [r.status_code for r in attempts] == [404] * len(attempts)
    assert api.get("/accounts").json()[0]["name"] == "Chequing"
    assert api.get("/transactions").json()["items"][0]["category"] == "Groceries"
    assert len(api.get("/goals").json()) == len(api.get("/paycheques").json()) == 1


def test_deleting_my_data_leaves_other_users_alone(api, other_api):
    _fill(api)
    _fill(other_api)
    assert other_api.post("/demo/reset").status_code == 204
    assert other_api.get("/accounts").json() == []
    assert api.get("/transactions").json()["total"] == 1
    assert other_api.get("/auth/me").status_code == 200  # the account itself stays


def test_alerts_are_kept_per_user(api, other_api):
    for client in (api, other_api):
        account = client.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
        client.post(
            "/transactions",
            json={
                "account_id": account["id"],
                "date": datetime.now(UTC).date().replace(day=1).isoformat(),
                "description": "Bistro",
                "amount": "-12.00",
                "category": "Dining",
            },
        )
        client.put("/budgets", json=[{"category": "Dining", "monthly_limit": "10.00"}])
    mine, theirs = api.get("/alerts").json(), other_api.get("/alerts").json()
    assert len(mine) == len(theirs) == 1
    assert mine[0]["id"] != theirs[0]["id"]
    assert other_api.patch(f"/alerts/{mine[0]['id']}", json={"read": True}).status_code == 404


def test_ask_buddy_only_sees_the_signed_in_users_transactions(api, other_api, monkeypatch, retriever):
    from app import services

    _fill(api)  # CAD 50.00 of groceries in November 2026, for the first user only
    route = {
        "tool": "spending_summary",
        "arguments": {"start_date": "2026-11-01", "end_date": "2026-11-30"},
        "reason": "Spending in November.",
    }
    monkeypatch.setattr(services, "get_retriever", lambda: retriever)
    spent = {}
    for name, client in (("first", api), ("second", other_api)):
        llm = ScriptedLLM(route, {"answer": "Here is your November spending."})
        monkeypatch.setattr(services, "get_llm_client", lambda llm=llm: llm)
        body = client.post("/agent/ask", json={"question": "How much did I spend in November 2026?"}).json()
        spent[name] = body["data"]["spending"]
    assert spent == {"first": "50.00", "second": "0.00"}


def test_cors_allows_credentials_for_configured_frontend_origin(anonymous_api):
    response = anonymous_api.options(
        "/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("access-control-allow-credentials") == "true"

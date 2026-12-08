"""CRUD endpoints: validation messages, corrections, goals, budgets, dashboard and demo."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.api.profile_routes import months_between


def test_account_validation_and_duplicate_name(api):
    assert (
        api.post("/accounts", json={"name": "Savings", "kind": "savings", "balance": "100.10"}).status_code
        == 201
    )
    duplicate = api.post("/accounts", json={"name": "Savings", "kind": "savings"})
    assert duplicate.status_code == 409 and "already" in duplicate.json()["detail"]
    bad_kind = api.post("/accounts", json={"name": "X", "kind": "crypto"})
    assert bad_kind.status_code == 422
    maturity = api.post("/accounts", json={"name": "Y", "kind": "savings", "maturity_date": "2027-01-01"})
    assert maturity.status_code == 422 and "GIC" in maturity.text


def test_paycheque_net_is_computed_or_checked(api):
    stub = {"employer": "Demo Employer", "pay_date": "2026-11-15", "gross": "1750.00",
            "income_tax": "225.85", "cpp": "95.45", "ei": "28.70"}  # fmt: skip
    created = api.post("/paycheques", json=stub).json()
    assert created["net"] == "1400.00"
    wrong = api.post("/paycheques", json={**stub, "net": "1500.00"})
    assert wrong.status_code == 422 and "1400.00" in wrong.text
    summary = api.get("/paycheques/summary", params={"year": 2026}).json()
    assert summary["count"] == 1 and summary["take_home_share"] == 0.8


def test_category_correction_is_final_and_recorded(api, db_session):
    from app.db.models import CategoryCorrection

    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
    csv_file = ("a.csv", b"Date,Description,Amount\n2026-11-04,PAYPAL *ETSY HANDMADE,-36.40\n")
    api.post("/transactions/import", data={"account_id": account["id"]}, files={"file": csv_file})
    row = api.get("/transactions").json()["items"][0]
    assert row["needs_review"] is True

    fixed = api.patch(f"/transactions/{row['id']}", json={"category": "shopping"}).json()
    assert (fixed["category"], fixed["category_source"], fixed["needs_review"]) == ("Shopping", "user", False)
    assert db_session.query(CategoryCorrection).one().new_category == "Shopping"
    assert api.patch(f"/transactions/{row['id']}", json={"category": "Crypto"}).status_code == 422
    assert api.patch("/transactions/999", json={"category": "Dining"}).status_code == 404


def test_goal_progress_and_monthly_need(api):
    goal = api.post("/goals", json={"name": "Trip", "target_amount": "1200", "saved_amount": "300",
                                    "target_date": "2099-01-01"}).json()  # fmt: skip
    assert (goal["progress"], goal["remaining"]) == (0.25, "900.00")
    assert Decimal(goal["monthly_needed"]) > 0
    assert months_between(date(2026, 12, 6), date(2027, 6, 30)) == 7
    assert months_between(date(2026, 12, 6), date(2026, 1, 1)) == 0


def test_budgets_reject_duplicate_categories(api):
    response = api.put("/budgets", json=[{"category": "Dining", "monthly_limit": "80"},
                                         {"category": "dining", "monthly_limit": "90"}])  # fmt: skip
    assert response.status_code == 422


def test_demo_seed_fills_dashboard_and_reset_clears_it(api):
    report = api.post("/demo/seed").json()
    assert report["imported"] == 11 and report["needs_review"] >= 1
    board = api.get("/dashboard", params={"month": "2026-11"}).json()
    assert board["profile"]["onboarded"] is True
    assert board["summary"]["income"] == "2800.00"  # matches the agent test set's hand-computed figure
    assert board["balances"]["net_worth"] == "10740.55"
    assert [m["month"] for m in board["trend"]] == ["2026-09", "2026-10", "2026-11"]
    assert api.get("/alerts").json(), "the seed runs the alerts job"

    assert api.post("/demo/reset").status_code == 204
    assert api.get("/profile").json()["onboarded"] is False
    assert api.get("/transactions").json()["total"] == 0


def test_dashboard_rejects_a_malformed_month(api):
    assert api.get("/dashboard", params={"month": "2026-13"}).status_code == 422


def test_unconfirmed_suggestions_do_not_count_toward_budgets(api):
    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
    csv_file = ("a.csv", b"Date,Description,Amount\n2026-11-04,PAYPAL *ETSY HANDMADE,-36.40\n")
    api.post("/transactions/import", data={"account_id": account["id"]}, files={"file": csv_file})
    board = api.get("/dashboard", params={"month": "2026-11"}).json()
    assert [c["category"] for c in board["summary"]["spending_by_category"]] == ["Uncategorized"]


def test_patch_rejects_null_for_required_fields_and_allows_clearing_optional_dates(api):
    acc = api.post(
        "/accounts",
        json={"name": "1Y GIC", "kind": "gic", "balance": "500.00", "maturity_date": "2027-01-01"},
    ).json()
    assert api.patch(f"/accounts/{acc['id']}", json={"balance": None}).status_code == 422
    assert api.patch(f"/accounts/{acc['id']}", json={"name": None}).status_code == 422
    cleared = api.patch(f"/accounts/{acc['id']}", json={"maturity_date": None})
    assert cleared.status_code == 200 and cleared.json()["maturity_date"] is None

    goal = api.post(
        "/goals", json={"name": "Trip", "target_amount": "500", "target_date": "2027-01-01"}
    ).json()
    assert api.patch(f"/goals/{goal['id']}", json={"target_amount": None}).status_code == 422
    cleared_goal = api.patch(f"/goals/{goal['id']}", json={"target_date": None})
    assert cleared_goal.status_code == 200 and cleared_goal.json()["target_date"] is None


def test_paycheque_summary_bounds_year_and_budgets_reject_unknown_category(api):
    assert api.get("/paycheques/summary", params={"year": 0}).status_code == 422
    assert api.get("/paycheques/summary", params={"year": 10000}).status_code == 422
    assert api.put("/budgets", json=[{"category": "Crypto", "monthly_limit": "50"}]).status_code == 422


def test_transaction_category_filter_matches_needs_review_semantics(api):
    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
    csv_file = ("a.csv", b"Date,Description,Amount\n2026-11-04,PAYPAL *ETSY HANDMADE,-36.40\n")
    api.post("/transactions/import", data={"account_id": account["id"]}, files={"file": csv_file})
    row = api.get("/transactions").json()["items"][0]
    assert row["needs_review"] is True
    guessed = row["category"]

    # Unconfirmed guesses appear under Uncategorized, not under the guessed category.
    uncat = api.get("/transactions", params={"category": "Uncategorized"}).json()["items"]
    assert [t["id"] for t in uncat] == [row["id"]]
    if guessed:
        assert api.get("/transactions", params={"category": guessed}).json()["items"] == []
        # Still filterable when explicitly browsing the review queue.
        in_queue = api.get("/transactions", params={"needs_review": True, "category": guessed}).json()[
            "items"
        ]
        assert [t["id"] for t in in_queue] == [row["id"]]


def test_net_worth_is_computed_by_the_api_and_credit_owed_cannot_be_negative(api):
    api.post("/accounts", json={"name": "Chequing", "kind": "chequing", "balance": "100.10"})
    api.post("/accounts", json={"name": "Savings", "kind": "savings", "balance": "0.20"})
    card = api.post("/accounts", json={"name": "Visa", "kind": "credit", "balance": "40.05"}).json()
    assert api.get("/accounts/net-worth").json() == {"net_worth": "60.25", "accounts": 3}

    negative = api.post("/accounts", json={"name": "Card 2", "kind": "credit", "balance": "-5.00"})
    assert negative.status_code == 422
    assert "amount owed" in negative.text
    assert api.patch(f"/accounts/{card['id']}", json={"balance": "-1.00"}).status_code == 422


def test_transaction_search_escapes_sql_like_wildcards(api):
    account = api.post("/accounts", json={"name": "Chequing", "kind": "chequing"}).json()
    csv_file = (
        "a.csv",
        b"Date,Description,Amount\n2026-11-04,TIM HORTONS,-4.50\n2026-11-05,SAVE 50% OUTLET,-20.00\n",
    )
    api.post("/transactions/import", data={"account_id": account["id"]}, files={"file": csv_file})
    assert api.get("/transactions", params={"q": "%%%%"}).json()["total"] == 0
    assert api.get("/transactions", params={"q": "___"}).json()["total"] == 0
    matched = api.get("/transactions", params={"q": "50%"}).json()["items"]
    assert [t["description"] for t in matched] == ["SAVE 50% OUTLET"]


def test_deleting_all_accounts_clears_stale_alerts(api):
    api.post("/demo/seed")
    assert api.get("/dashboard").json()["alerts"]["unread"] > 0
    for account in api.get("/accounts").json():
        assert api.delete(f"/accounts/{account['id']}").status_code == 204
    assert api.get("/dashboard").json()["alerts"]["unread"] == 0
    assert api.get("/alerts", params={"unread_only": True}).json() == []


def test_status_reports_vision_capability(api):
    status = api.get("/status").json()
    assert "vision" in status
    assert isinstance(status["vision"]["enabled"], bool)

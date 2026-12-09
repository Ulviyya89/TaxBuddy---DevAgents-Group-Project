"""
TaxBuddy - synthetic bank transaction generator (owner: Emmanuel).

Why this file exists
--------------------
The ML model learns to predict a category from a bank description such as
"POS PURCHASE LOBLAWS #1043 OTTAWA ON". If we generated clean descriptions with
one fixed rule per merchant, the model would just memorise our rule and score
~100%. That number would be meaningless (the professor's red flag #1).

So this generator deliberately makes the data hard and realistic:
  1. Noisy descriptions - POS prefixes, store numbers, cities, random casing,
     extra spaces, truncation like real bank statements.
  2. Typos - swapped, dropped or doubled letters ("LOBLWAS", "SHOPPERSS").
  3. Ambiguous merchants - the same merchant can be different categories
     (WALMART = Groceries or Shopping, UBER = Transport or Dining,
     AMAZON = Shopping or Subscriptions, COSTCO = Groceries/Shopping/Transport).
  4. Label noise - a small % of rows get a "human mistake" label.
  5. Unseen-merchant test set - some merchants are held out completely, so the
     model is tested on stores it never saw in training.

Outputs (data/raw/):
  transactions_raw.csv   - everything, with some deliberate quality problems
                           (blank amounts, mixed date formats, duplicates)
                           for clean_transactions.py to fix.

Run:  python data/generate_transactions.py
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
N_ROWS = 6000  # total transactions to generate
HOLDOUT_SHARE = 0.30  # share of merchants per category kept out of training
LABEL_NOISE = 0.03  # 3% of labels are "human mistakes"
TYPO_RATE = 0.15  # 15% of descriptions get a typo
RAW_ISSUE_RATE = 0.02  # 2% rows get a data-quality issue to clean later

OUT_DIR = Path(__file__).resolve().parent / "raw"

CATEGORIES = [
    "Groceries",
    "Dining",
    "Transport",
    "Housing",
    "Utilities & Phone",
    "Shopping",
    "Subscriptions",
    "Health",
    "Education",
    "Income",
    "Transfers",
    "Bank Fees",
]

# Merchant pools: category -> list of merchant names (as they appear on a statement).
MERCHANTS = {
    "Groceries": [
        "LOBLAWS",
        "METRO",
        "FRESHCO",
        "NO FRILLS",
        "FOOD BASICS",
        "FARM BOY",
        "SOBEYS",
        "T&T SUPERMARKET",
        "GIANT TIGER",
        "ADONIS",
        "IGA",
        "AFRO CARIBBEAN MKT",
        "VALU-MART",
        "INDEPENDENT GROCER",
    ],
    "Dining": [
        "TIM HORTONS",
        "MCDONALDS",
        "A&W",
        "SUBWAY",
        "STARBUCKS",
        "PIZZA PIZZA",
        "SHAWARMA PALACE",
        "OSMOWS",
        "MARY BROWNS",
        "HARVEYS",
        "BURGER KING",
        "THAI EXPRESS",
        "SUSHI SHOP",
        "SECOND CUP",
        "POPEYES",
    ],
    "Transport": [
        "OC TRANSPO",
        "PRESTO",
        "PETRO-CANADA",
        "ESSO",
        "SHELL",
        "VIA RAIL",
        "GREYHOUND",
        "ULTRAMAR",
        "PIONEER",
        "CITY OF OTTAWA PARKING",
        "IMPARK",
        "ENTERPRISE RENT",
    ],
    "Housing": [
        "MINTO PROPERTIES",
        "CLV GROUP",
        "TALOS PROPERTY MGMT",
        "HAZELVIEW",
        "TIMBERCREEK RENT",
        "SKYLINE LIVING",
        "PARKVIEW RENTALS",
        "OTTAWA COMMUNITY HOUSING",
    ],
    "Utilities & Phone": [
        "HYDRO OTTAWA",
        "ENBRIDGE GAS",
        "ROGERS",
        "BELL CANADA",
        "FIDO",
        "KOODO",
        "FREEDOM MOBILE",
        "VIRGIN PLUS",
        "PUBLIC MOBILE",
        "TEKSAVVY",
        "CHATR",
    ],
    "Shopping": [
        "WINNERS",
        "HOMESENSE",
        "CANADIAN TIRE",
        "DOLLARAMA",
        "BEST BUY",
        "IKEA",
        "SPORT CHEK",
        "THE BAY",
        "H&M",
        "OLD NAVY",
        "STAPLES",
        "MARSHALLS",
        "UNIQLO",
        "SEPHORA",
    ],
    "Subscriptions": [
        "NETFLIX",
        "SPOTIFY",
        "DISNEY PLUS",
        "CRAVE",
        "GOOGLE STORAGE",
        "YOUTUBE PREMIUM",
        "MICROSOFT 365",
        "GOODLIFE FITNESS",
        "PLANET FITNESS",
        "AUDIBLE",
    ],
    "Health": [
        "REXALL",
        "JEAN COUTU",
        "LONDON DRUGS",
        "APPLETREE MEDICAL",
        "OTTAWA DENTAL CLINIC",
        "PHARMASAVE",
        "GUARDIAN PHARMACY",
        "SPECSAVERS",
        "LIFELABS",
    ],
    "Education": [
        "LAMBTON COLLEGE",
        "ALGONQUIN COLLEGE",
        "CARLETON UNIVERSITY",
        "UOTTAWA",
        "COURSERA",
        "UDEMY",
        "CHAPTERS INDIGO",
        "PEARSON EDUCATION",
        "DUOLINGO",
    ],
    "Income": [
        "PAYROLL DEP A&W",
        "PAYROLL DEP LOBLAW COS",
        "DIRECT DEP CANADA",
        "CRA GST/HST CREDIT",
        "CRA ONTARIO TRILLIUM",
        "PAYROLL DEP WALMART",
        "PAYROLL DEP AMAZON CA",
        "DIRECT DEP SHOPIFY",
    ],
    "Transfers": [
        "INTERAC E-TRANSFER TO",
        "INTERAC E-TRANSFER FROM",
        "TFR TO SAVINGS",
        "TFR FROM CHEQUING",
        "WISE TRANSFER",
        "REMITLY",
        "WESTERN UNION",
        "PAYPAL TRANSFER",
    ],
    "Bank Fees": [
        "MONTHLY ACCOUNT FEE",
        "NSF FEE",
        "OVERDRAFT INTEREST",
        "INTERAC FEE",
        "ATM FEE NON-NETWORK",
        "FOREIGN TXN FEE",
        "ANNUAL CARD FEE",
    ],
}

# Ambiguous merchants: the same name can belong to several categories.
# The probabilities say how often each category is the true label.
# A perfect model can NOT get these all right from the description alone,
# which is exactly why the score should stay below 0.95.
AMBIGUOUS = {
    "WALMART": {"Groceries": 0.55, "Shopping": 0.45},
    "COSTCO": {"Groceries": 0.50, "Shopping": 0.30, "Transport": 0.20},
    "AMAZON": {"Shopping": 0.75, "Subscriptions": 0.25},
    "UBER": {"Transport": 0.60, "Dining": 0.40},
    "SHOPPERS DRUG MART": {"Health": 0.60, "Shopping": 0.25, "Groceries": 0.15},
    "PAYPAL": {"Shopping": 0.50, "Subscriptions": 0.30, "Transfers": 0.20},
    "INTERAC E-TRANSFER": {"Transfers": 0.70, "Housing": 0.30},
    "CIRCLE K": {"Transport": 0.65, "Groceries": 0.20, "Dining": 0.15},
    "APPLE.COM/BILL": {"Subscriptions": 0.80, "Education": 0.20},
}

# Typical amount ranges (CAD). Negative = money out, positive = money in.
AMOUNTS = {
    "Groceries": (-180, -8),
    "Dining": (-60, -3),
    "Transport": (-90, -3),
    "Housing": (-1800, -650),
    "Utilities & Phone": (-160, -25),
    "Shopping": (-350, -5),
    "Subscriptions": (-70, -3),
    "Health": (-250, -6),
    "Education": (-2500, -10),
    "Income": (300, 2600),
    "Transfers": (-800, 800),
    "Bank Fees": (-50, -1),
}

PREFIXES = [
    "",
    "",
    "",
    "POS PURCHASE ",
    "VISA DEBIT ",
    "DEBIT CARD ",
    "SQ *",
    "TST* ",
    "PURCHASE ",
    "CONTACTLESS ",
    "PRE-AUTH ",
]
CITIES = [
    "",
    "",
    " OTTAWA ON",
    " OTTAWA",
    " GATINEAU QC",
    " NEPEAN ON",
    " KANATA ON",
    " TORONTO ON",
    " ORLEANS ON",
]


def add_typo(text, rng):
    """Introduce one realistic typo: swap, drop or double a letter."""
    letters = [i for i, c in enumerate(text) if c.isalpha()]
    if len(letters) < 4:
        return text
    i = rng.choice(letters[1:-1])
    kind = rng.choice(["swap", "drop", "double"])
    if kind == "swap" and i + 1 < len(text):
        return text[:i] + text[i + 1] + text[i] + text[i + 2 :]
    if kind == "drop":
        return text[:i] + text[i + 1 :]
    return text[:i] + text[i] + text[i:]


def noisy_description(merchant, rng):
    """Turn a clean merchant name into a messy bank-statement string."""
    name = merchant
    if rng.random() < TYPO_RATE:
        name = add_typo(name, rng)
    store_no = f" #{rng.randint(100, 9999)}" if rng.random() < 0.45 else ""
    desc = f"{rng.choice(PREFIXES)}{name}{store_no}{rng.choice(CITIES)}"
    # Casing varies by bank export
    style = rng.random()
    if style < 0.15:
        desc = desc.lower()
    elif style < 0.30:
        desc = desc.title()
    # Double spaces and truncation (many banks cut at ~30 characters)
    if rng.random() < 0.10:
        desc = desc.replace(" ", "  ", 1)
    if rng.random() < 0.15:
        desc = desc[: rng.randint(14, 30)]
    return desc.strip()


def split_merchants(rng):
    """Hold out ~30% of merchants per category. Held-out merchants never appear in training."""
    seen, unseen = {}, {}
    for cat, names in MERCHANTS.items():
        names = names[:]
        rng.shuffle(names)
        k = max(2, round(len(names) * HOLDOUT_SHARE))
        unseen[cat], seen[cat] = names[:k], names[k:]
    return seen, unseen


def pick_label(merchant_cat, rng):
    """Return the true label, sometimes replaced by a human labelling mistake."""
    if rng.random() < LABEL_NOISE:
        return rng.choice([c for c in CATEGORIES if c != merchant_cat]), True
    return merchant_cat, False


def random_date(rng):
    start = date(2026, 1, 1)
    return start + timedelta(days=rng.randint(0, 333))  # Jan 1 - Nov 30, 2026


def make_row(rng, merchant, cat, pool):
    label, noisy = pick_label(cat, rng)
    lo, hi = AMOUNTS[cat]
    amount = round(rng.uniform(lo, hi), 2)
    if amount == 0:
        amount = -1.00
    return {
        "date": random_date(rng).isoformat(),
        "description": noisy_description(merchant, rng),
        "amount": f"{amount:.2f}",
        "category": label,
        "merchant": merchant,  # clean merchant name (for grouping/leakage checks, NOT a model feature)
        "merchant_pool": pool,  # seen | unseen | ambiguous
        "label_noise": int(noisy),  # 1 if this label is a deliberate mistake
    }


def inject_raw_issues(rows, rng):
    """Add realistic data-quality problems so the cleaning step has something to fix."""
    n = int(len(rows) * RAW_ISSUE_RATE)
    for r in rng.sample(rows, n):
        issue = rng.choice(["blank_amount", "date_format", "whitespace", "blank_category", "currency"])
        if issue == "blank_amount":
            r["amount"] = ""
        elif issue == "date_format":
            y, m, d = r["date"].split("-")
            r["date"] = f"{d}/{m}/{y}"
        elif issue == "whitespace":
            r["description"] = f"   {r['description']}   "
        elif issue == "blank_category":
            r["category"] = ""
        elif issue == "currency":
            r["amount"] = f"${r['amount']}"
    # Exact duplicate rows (same as a double CSV import)
    rows.extend(dict(r) for r in rng.sample(rows, n // 2))
    return rows


def main():
    rng = random.Random(SEED)
    seen, unseen = split_merchants(rng)

    rows = []
    for _ in range(N_ROWS):
        r = rng.random()
        if r < 0.12:  # 12% ambiguous merchants
            merchant = rng.choice(list(AMBIGUOUS))
            dist = AMBIGUOUS[merchant]
            cat = rng.choices(list(dist), weights=list(dist.values()))[0]
            pool = "ambiguous"
        else:
            cat = rng.choice(CATEGORIES)
            # ~25% of rows come from unseen merchants, used only for testing
            if rng.random() < 0.25:
                merchant, pool = rng.choice(unseen[cat]), "unseen"
            else:
                merchant, pool = rng.choice(seen[cat]), "seen"
        rows.append(make_row(rng, merchant, cat, pool))

    rows = inject_raw_issues(rows, rng)
    rng.shuffle(rows)
    for i, row in enumerate(rows, 1):
        row["transaction_id"] = f"T{i:05d}"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "transaction_id",
        "date",
        "description",
        "amount",
        "category",
        "merchant",
        "merchant_pool",
        "label_noise",
    ]
    out = OUT_DIR / "transactions_raw.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows -> {out}")
    print("Unseen (held-out) merchants:")
    for cat in CATEGORIES:
        print(f"  {cat:18s} {', '.join(unseen[cat])}")


if __name__ == "__main__":
    main()

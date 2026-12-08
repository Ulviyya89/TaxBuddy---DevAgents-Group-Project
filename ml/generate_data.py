"""Generate the synthetic labelled transactions the category classifier learns from.

Run: ``.venv/bin/python ml/generate_data.py`` (writes ``ml/data/labelled_transactions.csv``).

Every row is invented: merchant names are public businesses or "Demo" placeholders, and
there are no people, account numbers or real statements. Rows imitate Canadian bank
exports (payment-network prefixes, store numbers, cities, reference codes, upper case,
occasional typos). Some merchants are genuinely ambiguous (Walmart and Costco sell
groceries and goods; Shoppers Drug Mart is a pharmacy and a store; Bell sells phone and
internet), so a perfect score is not possible and the confusion matrix has something to
say. The seed is fixed, so the file is reproducible.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

SEED = 2026
ROWS = 6000
OUT = Path(__file__).resolve().parent / "data" / "labelled_transactions.csv"

# category -> (merchants, typical amount range in CAD, sign)
MERCHANTS: dict[str, tuple[list[str], tuple[float, float], int]] = {
    "Groceries": (
        [
            "LOBLAWS",
            "NO FRILLS",
            "METRO",
            "SOBEYS",
            "FRESHCO",
            "FOOD BASICS",
            "T&T SUPERMARKET",
            "FARM BOY",
            "ADONIS",
            "LONGOS",
            "FORTINOS",
            "ZEHRS",
            "VALU-MART",
            "INDEPENDENT GROCER",
            "GALLERIA SUPERMARKET",
            "NATIONS FRESH FOODS",
            "Demo Fresh Market",
            "Demo Corner Grocery",
            "BULK BARN",
            "RABBA FINE FOODS",
        ],
        (6, 160),
        -1,
    ),
    "Dining": (
        [
            "TIM HORTONS",
            "STARBUCKS",
            "MCDONALD'S",
            "A&W",
            "SUBWAY",
            "UBER EATS",
            "DOORDASH",
            "SKIP THE DISHES",
            "PIZZA PIZZA",
            "OSMOWS",
            "MARY BROWNS",
            "CHIPOTLE",
            "Demo Bistro",
            "Demo Pizza",
            "PHO HUNG",
            "SUSHI SHOP",
            "BURRITO BOYZ",
            "HARVEYS",
            "BARBURRITO",
            "POPEYES",
            "SECOND CUP",
            "BALZACS COFFEE",
        ],
        (3, 70),
        -1,
    ),
    "Transport": (
        [
            "PRESTO AUTOLOAD",
            "PRESTO FARE",
            "TTC",
            "UBER *TRIP",
            "LYFT RIDE",
            "GO TRANSIT",
            "PETRO-CANADA",
            "SHELL",
            "ESSO",
            "Demo Bus Fare",
            "Demo Transit Monthly Pass",
            "VIA RAIL",
            "GREEN P PARKING",
            "IMPARK",
            "BIKE SHARE TORONTO",
            "MIWAY",
            "OC TRANSPO",
            "PIONEER GAS",
        ],
        (3, 140),
        -1,
    ),
    "Housing": (
        [
            "Demo Property Mgmt",
            "PROPERTY MGMT RENT",
            "RENT PAYMENT",
            "PAD RENT LANDLORD",
            "CONDO FEES",
            "STUDENT RESIDENCE FEES",
            "Demo Rentals Ltd",
            "TENANT INSURANCE",
            "HOUSING CO-OP",
        ],
        (500, 1800),
        -1,
    ),
    "Utilities": (
        [
            "TORONTO HYDRO",
            "ENBRIDGE GAS",
            "ALECTRA UTILITIES",
            "HYDRO OTTAWA",
            "CITY OF TORONTO WATER",
            "BELL INTERNET",
            "ROGERS INTERNET",
            "TECHSAVVY INTERNET",
            "RELIANCE HOME COMFORT",
            "HYDRO ONE",
        ],
        (30, 180),
        -1,
    ),
    "Phone": (
        [
            "ROGERS WIRELESS",
            "BELL MOBILITY",
            "TELUS MOBILITY",
            "FIDO MOBILE",
            "KOODO MOBILE",
            "FREEDOM MOBILE",
            "VIRGIN PLUS",
            "PUBLIC MOBILE",
            "CHATR WIRELESS",
            "LUCKY MOBILE",
            "Demo Mobile",
        ],
        (25, 95),
        -1,
    ),
    "Subscriptions": (
        [
            "NETFLIX.COM",
            "SPOTIFY",
            "DISNEY PLUS",
            "CRAVE",
            "APPLE.COM/BILL",
            "GOOGLE *YOUTUBEPREMIUM",
            "AMAZON PRIME MEMBERSHIP",
            "ADOBE CREATIVE CLD",
            "MICROSOFT 365",
            "DROPBOX",
            "OPENAI *CHATGPT SUBSCR",
            "AUDIBLE",
            "PATREON MEMBERSHIP",
        ],
        (3, 30),
        -1,
    ),
    "Shopping": (
        [
            "AMAZON.CA",
            "AMZN MKTP CA",
            "WALMART",
            "CANADIAN TIRE",
            "IKEA",
            "BEST BUY",
            "WINNERS",
            "H&M",
            "UNIQLO",
            "DOLLARAMA",
            "HOME DEPOT",
            "STAPLES",
            "INDIGO BOOKS",
            "SPORT CHEK",
            "MARSHALLS",
            "Demo Outlet",
            "COSTCO WHOLESALE",
            "SHOPPERS DRUG MART",
            "STRUCTUBE",
            "ARITZIA",
        ],
        (5, 250),
        -1,
    ),
    "Entertainment": (
        [
            "CINEPLEX",
            "STEAM PURCHASE",
            "PLAYSTATION NETWORK",
            "TICKETMASTER",
            "ROYAL ONTARIO MUSEUM",
            "LOCAL BOWLING",
            "RIPLEYS AQUARIUM",
            "XBOX LIVE",
            "EVENTBRITE",
            "SCOTIABANK ARENA",
            "THE REC ROOM",
        ],
        (8, 120),
        -1,
    ),
    "Health": (
        [
            "SHOPPERS DRUG MART",
            "REXALL PHARMACY",
            "GUARDIAN PHARMACY",
            "DOWNTOWN DENTAL",
            "CITY PHYSIO",
            "GOODLIFE FITNESS",
            "WALK-IN CLINIC",
            "EYE CARE OPTOMETRY",
            "LIFELABS",
            "PLANET FITNESS",
        ],
        (8, 220),
        -1,
    ),
    # Personal care and services. Gyms stay in Health, where the app has always put them.
    "Personal": (
        [
            "FIRST CHOICE HAIRCUTTERS",
            "GREAT CLIPS",
            "Demo Barber Shop",
            "KING ST BARBERS",
            "Demo Hair Studio",
            "POLISHED NAIL BAR",
            "SPOTLESS DRY CLEANERS",
            "Demo Laundromat",
            "COIN LAUNDRY",
            "Demo Day Spa",
            "BROW AND LASH STUDIO",
        ],
        (8, 140),
        -1,
    ),
    "Education": (
        [
            "UNIVERSITY OF TORONTO FEES",
            "SENECA POLYTECHNIC",
            "HUMBER COLLEGE",
            "YORK UNIVERSITY",
            "GEORGE BROWN COLLEGE",
            "UOFT BOOKSTORE",
            "PEARSON EDUCATION",
            "COURSERA",
            "IELTS EXAM FEE",
            "WES CANADA",
            "TMU TUITION",
            "CENTENNIAL COLLEGE",
        ],
        (20, 2500),
        -1,
    ),
    "Fees": (
        [
            "MONTHLY ACCOUNT FEE",
            "NSF FEE",
            "OVERDRAFT INTEREST",
            "INTERAC E-TRANSFER FEE",
            "SERVICE CHARGE",
            "ATM WITHDRAWAL FEE",
            "FOREIGN TRANSACTION FEE",
            "ANNUAL CARD FEE",
            "PAPER STATEMENT FEE",
        ],
        (1, 45),
        -1,
    ),
    "Income": (
        [
            "PAYROLL DEPOSIT",
            "Payroll Demo Employer",
            "DIRECT DEPOSIT SALARY",
            "CANADA FED GST/HST CREDIT",
            "CRA TAX REFUND",
            "ONTARIO TRILLIUM BENEFIT",
            "INTEREST PAID",
            "SCHOLARSHIP DEPOSIT",
            "Demo Campus Job PAY",
            "MOBILE CHEQUE DEPOSIT",
        ],
        (40, 2600),
        1,
    ),
    "Transfer": (
        [
            "TRANSFER TO SAVINGS",
            "Transfer from chequing",
            "ONLINE BANKING TRANSFER",
            "TFR-TO SAV",
            "INTERNAL TRANSFER",
            "PAYMENT - THANK YOU",
            "VISA PAYMENT ONLINE",
            "TFR-FR CHQ",
        ],
        (20, 1500),
        0,
    ),
}

# More stores per category, so the model learns what a category looks like across many
# names instead of memorizing a few. Several share a category's everyday words ("rent",
# "pharmacy", "salon"); many share none, as real statements do. None was added to the
# baseline's KEYWORDS, so the keyword hints don't get them for free.
MORE_MERCHANTS: dict[str, list[str]] = {
    "Groceries": [
        "FOOD BASICS MAX", "Demo Halal Meats", "PAT CENTRAL", "H MART", "Demo Produce Stand",
        "WHOLE FOODS MARKET", "SUPERSTORE", "Demo Village Grocer", "OCEANS FRESH FOOD",
        "ARZ FINE FOODS", "FOODLAND", "Demo Bakery and Deli",
    ],
    "Dining": [
        "BOOSTER JUICE", "WENDYS", "BURGER KING", "Demo Ramen House", "FIVE GUYS", "PAPA JOHNS",
        "Demo Shawarma", "MR SUB", "DAVIDS TEA", "Demo Food Truck", "KFC", "THAI EXPRESS",
        "Demo Dumpling Bar", "COWS CREAMERY",
    ],
    "Transport": [
        "UP EXPRESS", "Demo Taxi Co", "BECK TAXI", "ULTRAMAR", "HUSKY", "CANADIAN TIRE GAS BAR",
        "Demo Car Share", "COMMUNAUTO", "YRT VIVA", "BRAMPTON TRANSIT", "GRT FARE", "PARK+ TORONTO",
    ],
    "Housing": [
        "E-TRANSFER RENT LANDLORD", "INTERAC E-TRF RENT", "Demo Apartments Inc", "SUITE RENT DEC",
        "Demo Student Housing", "WOODBINE HEIGHTS RENT", "MORTGAGE PAYMENT", "Demo Condo Corp",
        "APARTMENT RENTAL", "HOME INSURANCE PREMIUM", "Demo Realty Leasing", "BASEMENT RENT",
    ],
    "Utilities": [
        "UTILITIES KINGSTON", "ELEXICON ENERGY", "Demo Water Services", "TOROHYDRO BILLPAY",
        "OAKVILLE HYDRO", "Demo Energy Co", "START.CA INTERNET", "DISTRIBUTEL", "TERAGO INTERNET",
        "ENERCARE",
    ],
    "Phone": [
        "TELUS", "ROGERS MOBILITY", "Demo Wireless", "BELL CANADA MOBILE", "EASTLINK WIRELESS",
        "FIZZ MOBILE", "PHONEBOX", "Demo Prepaid Top-Up", "SPEAKOUT WIRELESS", "VIDEOTRON MOBILE",
    ],
    "Subscriptions": [
        "NINTENDO ONLINE", "PARAMOUNT PLUS", "APPLE MUSIC", "ICLOUD STORAGE", "CANVA PRO",
        "DUOLINGO PLUS", "Demo News Digital", "GLOBE DIGITAL SUB", "LINKEDIN PREMIUM",
        "Demo Meal Kit Plan", "GITHUB SPONSORS", "TWITCH SUB",
    ],
    "Shopping": [
        "THE BAY", "SIMONS", "OLD NAVY", "GAP", "Demo Thrift Store", "LULULEMON", "MEC",
        "Demo Electronics", "THE SOURCE", "MICHAELS", "HOMESENSE", "JYSK", "ROOTS", "SHEIN",
    ],
    "Entertainment": [
        "Demo Escape Room", "LANDMARK CINEMAS", "TIFF LIGHTBOX", "Demo Comedy Club",
        "CANADAS WONDERLAND", "AGO TICKETS", "Demo Karaoke", "EPIC GAMES STORE", "TOP GOLF",
        "Demo Arcade", "TORONTO ZOO", "Demo Concert Hall",
    ],
    "Health": [
        "Demo Pharmacy", "PHARMASAVE", "Demo Family Dentist", "SMILE DENTAL CENTRE",
        "Demo Massage Therapy", "IRIS OPTOMETRISTS", "LENSCRAFTERS", "DYNACARE LAB",
        "Demo Chiropractic", "LOBLAW PHARMACY", "Demo Counselling", "FIT4LESS",
    ],
    "Personal": [
        "Demo Hair Salon", "SUPERCUTS", "MAGICUTS", "Demo Nail Spa", "Demo Tailor",
        "QUICK STITCH ALTERATIONS", "Demo Wash and Fold", "Demo Beauty Bar", "WAX ON STUDIO",
        "Demo Shoe Repair", "THREADING STUDIO", "Demo Grooming Lounge",
    ],
    "Education": [
        "MCMASTER UNIVERSITY", "UNIVERSITY OF WATERLOO", "Demo Language School", "SHERIDAN COLLEGE",
        "DUOLINGO ENGLISH TEST", "Demo Tutoring Centre", "UDEMY", "CAMBRIDGE ENGLISH EXAM",
        "OTTAWA U TUITION", "Demo Textbook Store", "Demo Coding Bootcamp", "CARLETON UNIVERSITY",
    ],
    "Fees": [
        "MONTHLY PLAN FEE", "E-TRANSFER RECEIVE FEE", "CHEQUE ORDER CHARGE", "STOP PAYMENT FEE",
        "CASH ADVANCE INTEREST", "PURCHASE INTEREST", "ACCOUNT MAINTENANCE", "WIRE TRANSFER CHARGE",
    ],
    "Income": [
        "Demo Restaurant Payroll", "PAYROLL DEP Demo Retail", "EI BENEFIT CANADA",
        "CANADA CHILD BENEFIT", "Demo Tutoring Income", "GIG PAYOUT Demo App", "OSAP DISBURSEMENT",
        "E-TRANSFER FROM Demo Client", "TIPS DEPOSIT", "Demo Bursary",
    ],
    "Transfer": [
        "TFR TO TFSA", "TRANSFER TO GIC", "E-TRANSFER TO SELF", "MOVE MONEY TO SAVINGS",
        "CREDIT CARD PAYMENT", "MASTERCARD PAYMENT", "AUTO SAVE TRANSFER", "TFR FROM SAVINGS",
    ],
}  # fmt: skip
for _category, _names in MORE_MERCHANTS.items():
    MERCHANTS[_category][0].extend(_names)

# Some merchants appear under two categories (see MERCHANTS); weight how often each applies.
AMBIGUOUS = {"WALMART": 0.4, "COSTCO WHOLESALE": 0.45}  # chance the row is Groceries, not Shopping
GROCERY_TWINS = ["WALMART SUPERCENTRE", "COSTCO WHOLESALE"]

CATEGORY_WEIGHTS = {
    "Groceries": 14,
    "Dining": 16,
    "Transport": 11,
    "Housing": 4,
    "Utilities": 5,
    "Phone": 4,
    "Subscriptions": 8,
    "Shopping": 12,
    "Entertainment": 5,
    "Health": 5,
    "Personal": 3,
    "Education": 3,
    "Fees": 3,
    "Income": 6,
    "Transfer": 4,
}
PREFIXES = [
    "",
    "",
    "",
    "POS PURCHASE ",
    "VISA DEBIT ",
    "INTERAC PURCHASE ",
    "PREAUTHORIZED DEBIT ",
    "CONTACTLESS ",
]
CITIES = [
    "TORONTO ON",
    "MISSISSAUGA ON",
    "OTTAWA ON",
    "BRAMPTON ON",
    "HAMILTON ON",
    "WATERLOO ON",
    "LONDON ON",
]
CARD_PREFIX_CATEGORIES = {
    "Groceries", "Dining", "Transport", "Shopping", "Entertainment", "Health", "Personal",
}  # fmt: skip


def _typo(text: str, rng: random.Random) -> str:
    """Drop or swap one letter, as truncated bank descriptions often do."""
    letters = [i for i, c in enumerate(text) if c.isalpha()]
    if len(letters) < 6:
        return text
    i = rng.choice(letters[1:-1])
    if rng.random() < 0.5:
        return text[:i] + text[i + 1 :]
    return text[:i] + text[i + 1] + text[i] + text[i + 2 :]


def describe(merchant: str, category: str, rng: random.Random) -> str:
    """Dress a merchant name up as a bank export would show it."""
    text = merchant
    if category in CARD_PREFIX_CATEGORIES:
        text = rng.choice(PREFIXES) + text
        if rng.random() < 0.55:
            text += f" #{rng.randint(10, 9999)}"
        if rng.random() < 0.5:
            text += " " + rng.choice(CITIES)
    elif category in ("Subscriptions", "Phone", "Utilities") and rng.random() < 0.5:
        text += " " + rng.choice([f"{rng.randint(1000, 9999)}", f"P{rng.randint(1, 9)}A{rng.randint(1, 9)}B"])
    elif category == "Transfer" and rng.random() < 0.5:
        text += f" {rng.randint(100000, 999999)}"
    if rng.random() < 0.5:
        text = text.upper()
    if rng.random() < 0.04:
        text = _typo(text, rng)
    return " ".join(text.split())


def make_row(rng: random.Random) -> dict[str, str]:
    category = rng.choices(list(CATEGORY_WEIGHTS), weights=list(CATEGORY_WEIGHTS.values()))[0]
    merchants, (low, high), sign = MERCHANTS[category]
    merchant = rng.choice(merchants)
    if category == "Shopping" and merchant in AMBIGUOUS and rng.random() < AMBIGUOUS[merchant]:
        category = "Groceries"
    if category == "Groceries" and rng.random() < 0.05:
        merchant = rng.choice(GROCERY_TWINS)
    amount = round(rng.triangular(low, high, low + (high - low) * 0.25), 2)  # most purchases are small
    if sign == 0:
        sign = rng.choice([-1, 1])
    elif category == "Shopping" and rng.random() < 0.05:
        sign = 1  # a refund
    return {
        "description": describe(merchant, category, rng),
        "amount": f"{sign * amount:.2f}",
        "merchant": merchant,
        "category": category,
    }


def main() -> None:
    rng = random.Random(SEED)
    rows = [make_row(rng) for _ in range(ROWS)]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["description", "amount", "merchant", "category"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()

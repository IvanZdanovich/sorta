"""Fixed categories (folders) and tag normalisation. Edit the lists to taste."""
import re
import unicodedata

DOCUMENT_CATEGORIES = [
    "Finance/Invoices", "Finance/Receipts", "Finance/Bank Statements", "Finance/Taxes",
    "Finance/Payroll", "Legal/Contracts", "Legal/Official Letters", "Identity", "Health",
    "Insurance", "Home", "Vehicles", "Work", "Education", "Travel Documents", "Correspondence",
    "Manuals", "Notes", "Reference", "Other Documents",
]
MEDIA_CATEGORIES = [
    "Travel", "People", "Events", "Nature", "City", "Pets & Animals", "Food", "Home Life",
    "Sports", "Art & Design", "Objects", "Screenshots", "Other",
]
DESCRIPTIONS = {  # the AI sorts by these
    "Finance/Invoices": "Bills and invoices asking for payment, including electricity, water, phone and internet bills",
    "Finance/Receipts": "Proof of a completed purchase from a shop, restaurant or online order",
    "Finance/Bank Statements": "Account and credit card statements, transfers",
    "Finance/Taxes": "Tax returns, tax assessments and letters from the tax office",
    "Finance/Payroll": "Payslips and salary statements",
    "Legal/Contracts": "Signed or draft agreements such as leases, employment and service contracts",
    "Legal/Official Letters": "Letters, decisions and fines from authorities and courts",
    "Identity": "Passports, ID cards, licences, birth and marriage certificates",
    "Health": "Medical reports, prescriptions, test results, vaccination records",
    "Insurance": "Insurance policies, claims and insurer letters",
    "Home": "Papers about a house or flat: plans, renovation, quotes for work, appliances",
    "Vehicles": "Papers about cars, motorcycles and bicycles: registration, service, repairs, accidents",
    "Work": "Job documents, projects, presentations and reports",
    "Education": "School and university papers, certificates, course material",
    "Travel Documents": "Tickets, bookings, itineraries and visas",
    "Correspondence": "Personal and business letters that fit nowhere more specific",
    "Manuals": "Instructions and user guides for products",
    "Notes": "Personal notes, lists and drafts",
    "Reference": "Articles, books and general information kept for later",
    "Other Documents": "Documents that fit no other group",
    "Travel": "Trips, holidays, landmarks and sights",
    "People": "Portraits, selfies and groups where people are the subject",
    "Events": "Birthdays, weddings, parties, concerts and celebrations",
    "Nature": "Landscapes, plants, sky and sea without a landmark",
    "City": "Streets, buildings and urban scenes",
    "Pets & Animals": "Pets and other animals",
    "Food": "Meals, drinks and cooking",
    "Home Life": "Everyday moments and rooms at home",
    "Sports": "Sport, training and matches",
    "Art & Design": "Illustrations, drawings, graphics and artworks",
    "Objects": "Single things and products",
    "Screenshots": "Captures of a computer or phone screen",
    "Other": "Pictures and videos that fit no other group",
}
EVENTS = [
    "birthday", "wedding", "christmas", "easter", "new-year", "halloween", "party", "concert", "festival",
    "graduation", "baptism", "funeral", "sports-event", "school-event", "conference", "picnic", "hike", "camping",
]
SHOTS = ["portrait", "duo", "group"]  # by number of people; says nothing about how they are related
FACETS = ["type", "event", "topic", "org", "person", "place", "year"]

ALIASES = {
    "bill": "invoice", "photograph": "photo", "picture": "photo", "movie": "video", "clip": "video",
    "screen-shot": "screenshot", "screen-capture": "screenshot", "agreement": "contract",
    "taxes": "tax", "automobile": "car", "seaside": "beach", "seashore": "beach", "couple": "duo",
}

# Types whose folder is unambiguous. They override the model's category, which is less reliable.
TYPE_CATEGORY = {
    "invoice": "Finance/Invoices", "utility-bill": "Finance/Invoices", "electricity-bill": "Finance/Invoices",
    "receipt": "Finance/Receipts", "bank-statement": "Finance/Bank Statements", "payslip": "Finance/Payroll",
    "tax-return": "Finance/Taxes", "contract": "Legal/Contracts", "lease": "Legal/Contracts",
    "passport": "Identity", "id-card": "Identity", "boarding-pass": "Travel Documents",
    "screenshot": "Screenshots",
}


def normalize_tag(name) -> str:
    text = unicodedata.normalize("NFKC", str(name)).lower().strip().lstrip("#")
    text = re.sub(r"[^\w]+", "-", text).replace("_", "-")
    text = re.sub(r"-+", "-", text).strip("-")[:40].strip("-")
    return ALIASES.get(text, text)


def parse_tag(raw: str) -> tuple[str, str] | None:
    """'org:Acme GmbH' -> ('org', 'acme-gmbh'). Without a known facet it is a topic."""
    facet, sep, name = str(raw).partition(":")
    if not sep or facet.strip().lower() not in FACETS:
        facet, name = "topic", raw
    name = normalize_tag(name)
    return (facet.strip().lower(), name) if name else None

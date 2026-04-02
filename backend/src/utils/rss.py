"""RSS feed configuration and parsing utilities."""

import re

# RSS feeds for news sources
RSS_FEEDS = {
    "the_hindu": [
        "https://www.thehindu.com/news/national/feeder/default.rss",
        "https://www.thehindu.com/news/international/feeder/default.rss",
        "https://www.thehindu.com/business/Economy/feeder/default.rss",
        "https://www.thehindu.com/sci-tech/science/feeder/default.rss",
        "https://www.thehindu.com/sci-tech/technology/feeder/default.rss",
        "https://www.thehindu.com/opinion/editorial/feeder/default.rss",
    ],
    "indian_express": [
        "https://indianexpress.com/section/india/feed/",
        "https://indianexpress.com/section/world/feed/",
        "https://indianexpress.com/section/business/economy/feed/",
        "https://indianexpress.com/section/explained/feed/",
        "https://indianexpress.com/section/opinion/editorials/feed/",
    ],
    "pib": [
        "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
    ],
}

# Sections to skip (not UPSC relevant)
SKIP_SECTIONS = {
    "sports", "entertainment", "lifestyle", "fashion", "food",
    "cricket", "football", "movies", "music", "celebrity",
    "horoscope", "comics", "puzzles", "games",
    "photos", "videos", "gallery", "city", "cities",
    "trending", "viral", "web stories", "auto", "tech reviews",
    "gadgets", "shopping", "deals", "recipe",
}

# --- PIB-specific filtering ---

# Devanagari Unicode range (U+0900 to U+097F)
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def is_hindi_text(text: str, threshold: float = 0.15) -> bool:
    """Return True if more than `threshold` fraction of characters are Devanagari."""
    if not text:
        return False
    hindi_chars = len(_DEVANAGARI_RE.findall(text))
    total_chars = len(text.strip())
    if total_chars == 0:
        return False
    return (hindi_chars / total_chars) > threshold


# Regex patterns for routine PIB titles that have zero UPSC value
PIB_SKIP_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"condolen",
        r"greetings?\s+(on|to)",
        r"birthday\s+wish",
        r"birth\s+anniversary.*greet",
        r"appointment\s+of\s+(new\s+)?ambassador",
        r"daily\s+bulletin",
        r"press\s+conference\s+schedule",
        r"photo\s+gallery",
        r"text\s+of\s+(pm|president).*(greeting|message|wish)",
        r"republic\s+day.*(greeting|wish|message)",
        r"independence\s+day.*(greeting|wish|message)",
        r"diwali.*(greeting|wish)",
        r"holi.*(greeting|wish)",
        r"eid.*(greeting|wish)",
        r"christmas.*(greeting|wish)",
        r"new\s+year.*(greeting|wish)",
        r"mann\s+ki\s+baat\s+.*text",
    ]
]

# Keywords that signal UPSC relevance — PIB articles must match at least one
PIB_UPSC_KEYWORDS = {
    # Polity & Governance
    "policy", "scheme", "amendment", "bill", "act", "ordinance", "parliament",
    "supreme court", "high court", "tribunal", "constitution", "fundamental",
    "governance", "election", "commission", "regulatory", "cabinet", "lok sabha",
    "rajya sabha", "panchayat", "municipality",
    # Economy
    "gdp", "fiscal", "budget", "rbi", "inflation", "trade", "export", "import",
    "tax", "gst", "fdi", "disinvestment", "subsidy", "niti aayog", "economic",
    "growth", "employment", "unemployment", "poverty", "msme",
    # International Relations
    "bilateral", "multilateral", "summit", "treaty", "agreement", "united nations",
    "g20", "brics", "asean", "quad", "diplomacy", "foreign", "indo-pacific",
    # Environment & Science
    "environment", "climate", "biodiversity", "isro", "drdo", "nuclear",
    "renewable", "solar", "mission", "satellite", "species", "forest",
    "pollution", "emission", "conservation", "wildlife",
    # Social & Development
    "education", "health", "tribal", "scheduled caste", "scheduled tribe",
    "women", "child", "welfare", "rural", "urban", "skill", "digital",
    "infrastructure", "railway", "highway", "smart city",
    # Security
    "security", "defense", "defence", "border", "cyber", "terrorism",
    "armed forces", "navy", "army", "air force",
}


def _matches_pib_keywords(text: str) -> bool:
    """Check if text contains at least one UPSC-relevant keyword."""
    text_lower = text.lower()
    return any(kw in text_lower for kw in PIB_UPSC_KEYWORDS)


def should_skip_pib_entry(entry: dict) -> bool:
    """PIB-specific filtering: Hindi detection + skip patterns + keyword gate."""
    title = entry.get("title", "")
    summary = entry.get("summary", "")

    # 1. Reject Hindi text
    if is_hindi_text(title) or is_hindi_text(summary):
        return True

    # 2. Skip routine PIB patterns
    for pattern in PIB_SKIP_PATTERNS:
        if pattern.search(title):
            return True

    # 3. Require at least one UPSC keyword
    combined = f"{title} {summary}"
    if not _matches_pib_keywords(combined):
        return True

    return False


def should_skip_entry(entry: dict, source: str = "") -> bool:
    """Check if an RSS entry should be skipped based on section/category and source."""
    tags = [t.get("term", "").lower() for t in entry.get("tags", [])]
    title = entry.get("title", "").lower()

    # General section filter
    for skip in SKIP_SECTIONS:
        if skip in title or any(skip in tag for tag in tags):
            return True

    # PIB-specific filtering
    if source.lower() == "pib":
        if should_skip_pib_entry(entry):
            return True

    return False

# ============================================================
# analysis.py: decides which trades are actually interesting
# ============================================================
#
# Most Form 4s are boring: awards, tax withholding, pre-planned sales.
# What tends to matter:
#   1. BIG open-market BUYS. Insiders sell for many reasons (a house,
#      taxes, school), but they usually buy for one: they think the
#      stock will go up.
#   2. CLUSTERS: several different insiders buying the same stock
#      around the same time.
#
# None of this predicts the future. It just finds trades worth a look.
# ============================================================

import datetime
import re  # "regular expressions": patterns for finding text

# Trades older than this many days aren't news anymore. (Sometimes people
# file very late, and a 2-year-old trade shows up in today's filings.)
MAX_AGE_DAYS = 30


def is_recent(trade, today=None):
    """True if the trade happened in the last MAX_AGE_DAYS days.

    "today" can be passed in so tests always get the same answer.
    """
    today = today or datetime.date.today()
    if not trade["date"]:
        return False
    try:
        # Turn text like "2026-12-22" into a real date.
        trade_date = datetime.date.fromisoformat(trade["date"][:10])
    except ValueError:
        return False
    # Subtracting two dates gives a gap; .days is its length in days.
    return (today - trade_date).days <= MAX_AGE_DAYS


# ---------- Sorting insiders into sections ----------

# The sections, in the order they appear on the website.
# Top executives come first: they know the most about the business.
SECTIONS = [
    "Top executives",
    "Board directors",
    "Big investors (10%+ owners)",
    "Other insiders",
]

# Words in a job title that mean "top executive".
# (Titles are messy, like "Chairman, President, and CEO", so we look for keywords.)
TOP_EXECUTIVE_WORDS = {"CEO", "CFO", "COO", "CTO", "CHIEF", "PRESIDENT",
                       "CHAIR", "CHAIRMAN", "CHAIRWOMAN", "CHAIRPERSON", "FOUNDER"}


def section_for(trade):
    """Decide which section a trade belongs in, based on the insider's role.

    If someone is BOTH (say, CEO and Director), the higher section wins.
    """
    # We must compare WHOLE WORDS. Checking letters alone is a trap:
    # "DIRECTOR" contains "CTO" (dire-CTO-r) and would count as a top executive!
    # re.findall(r"[A-Z]+", ...) splits text into words made of letters:
    #   "Co-Founder, Director" -> ["CO", "FOUNDER", "DIRECTOR"]
    words = re.findall(r"[A-Z]+", trade["role"].upper())

    # "Vice President" is not THE President, so drop the word after each "VICE".
    # zip(words, [""] + words) pairs each word with the word before it.
    words = [word for word, before in zip(words, [""] + words) if before != "VICE"]

    # any(...) is True if at least one of the words is a top-executive word.
    if any(word in TOP_EXECUTIVE_WORDS for word in words):
        return "Top executives"
    if "DIRECTOR" in words:
        return "Board directors"
    if "10% OWNER" in trade["role"].upper():
        return "Big investors (10%+ owners)"
    return "Other insiders"


def group_by_section(trades):
    """Return a dictionary: section name -> list of trades, in SECTIONS order."""
    # Start every section with an empty list, so empty sections still exist.
    groups = {name: [] for name in SECTIONS}
    for trade in trades:
        groups[section_for(trade)].append(trade)
    return groups


def is_open_market_buy(trade, today=None):
    """True if this is a recent open-market buy (code P) of a stock-market company."""
    return (
        trade["code"] == "P"
        and trade["value"] is not None
        and trade["ticker"] != ""        # "" means not on the stock market
        and is_recent(trade, today)
    )


def merge_duplicate_trades(trades):
    """Combine trades that are really the SAME purchase reported twice.

    Example from real data: a director who works at an investment fund
    reports the fund's $8M purchase, and the fund ALSO reports it.
    Same stock, same day, same shares, same price: that's one trade, not two.
    Counting it twice would make $8M look like $16M.
    """
    merged = {}  # key -> the one trade we keep
    for trade in trades:
        # A TUPLE (values in round brackets) can be a dictionary key.
        key = (trade["ticker"], trade["date"], trade["code"], trade["shares"], trade["price"])
        # Two identical rows inside the SAME filing are two real trades
        # (e.g. two accounts), so give the second one its own key.
        while key in merged and merged[key].get("link") == trade.get("link"):
            key = key + ("again",)
        if key not in merged:
            # dict(trade) makes a COPY, so we never change the original.
            merged[key] = dict(trade)
        elif trade["insider"] not in merged[key]["insider"]:
            merged[key]["insider"] += " / " + trade["insider"]
    return list(merged.values())


def big_buys(trades, min_value, today=None):
    """Open-market buys worth at least min_value dollars, biggest first."""
    # A LIST COMPREHENSION: build a list from another list, keeping
    # only the items where the "if" part is True.
    buys = [t for t in merge_duplicate_trades(trades)
            if is_open_market_buy(t, today) and t["value"] >= min_value]

    # sorted(..., key=..., reverse=True) sorts from biggest to smallest.
    # "lambda t: t["value"]" is a tiny unnamed function meaning "sort by value".
    return sorted(buys, key=lambda t: t["value"], reverse=True)


def find_clusters(trades, min_insiders=2, today=None):
    """Find companies where at least `min_insiders` DIFFERENT people bought.

    Returns a list of dictionaries, biggest total first, like:
      {"ticker": "XYZ", "company": "XYZ Corp", "insiders": [...], "total_value": 1250000.0}
    """
    # Group the buys by company. Each company gets its own entry.
    groups = {}
    for trade in merge_duplicate_trades(trades):
        if not is_open_market_buy(trade, today):
            continue  # "continue" skips to the next trade in the loop
        key = trade["ticker"]
        if key not in groups:
            groups[key] = {
                "ticker": trade["ticker"],
                "company": trade["company"],
                "insiders": set(),  # a SET is like a list that ignores duplicates
                "total_value": 0.0,
            }
        groups[key]["insiders"].add(trade["insider"])
        groups[key]["total_value"] += trade["value"]

    clusters = []
    for group in groups.values():
        if len(group["insiders"]) >= min_insiders:
            group["insiders"] = sorted(group["insiders"])  # set -> sorted list
            group["total_value"] = round(group["total_value"], 2)
            clusters.append(group)

    return sorted(clusters, key=lambda c: c["total_value"], reverse=True)


def money(amount):
    """Format a number as money: 1234567.8 -> "$1,234,568"."""
    if amount is None:
        return "unknown"
    # In an f-string, ":,.0f" means: commas every 3 digits, 0 decimal places.
    return f"${amount:,.0f}"


def post_draft(trade):
    """Write a draft Instagram caption for one buy.

    ALWAYS check the numbers against the real filing (the link) before posting.
    """
    name = trade["ticker"]
    lines = [
        f"🚨 Insider buy: ${name}",  # $TSLA style "cashtags" are how stocks are tagged online
        "",
        f"{trade['insider']} ({trade['role']}) just bought "
        f"{trade['shares']:,.0f} shares of {trade['company']} "
        f"at about ${trade['price']:,.2f} each.",
        "",
        f"💰 Total: {money(trade['value'])}",
        f"📅 Trade date: {trade['date']}",
    ]
    if trade["shares_after"]:
        lines.append(f"📊 Now owns: {trade['shares_after']:,.0f} shares")
    lines += [
        "",
        "Insiders sell for lots of reasons. They usually buy for one.",
        "",
        "Source: public SEC Form 4 filing. Not financial advice.",
        "",
        f"#insidertrading #stocks #{name.lower()} #investing #sec",
    ]
    return "\n".join(lines)  # "\n" is a new line

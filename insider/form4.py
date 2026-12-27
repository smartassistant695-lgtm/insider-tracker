# ============================================================
# form4.py: reads ONE Form 4 filing and pulls out the trades
# ============================================================
#
# A Form 4 is written in XML, a format where data sits inside tags:
#     <issuerName>Apple Inc.</issuerName>
# This file turns that XML into simple Python dictionaries like:
#     {"ticker": "AAPL", "insider": "Newstead Jennifer", "action": "Sell", ...}
#
# This file never touches the internet. It only reads text it's given.
# That makes it easy to test (see tests/test_form4.py).
# ============================================================

# xml.etree.ElementTree comes with Python. It understands XML.
# "as ET" gives it a short nickname so we can type ET instead of the long name.
import xml.etree.ElementTree as ET


# Every trade on a Form 4 has a one-letter code. The ones that matter most:
#   P = the insider BOUGHT shares with their own money on the open market
#   S = the insider SOLD shares on the open market
# The rest are mostly paperwork (awards, options, taxes, gifts).
TRANSACTION_CODES = {
    "P": "Buy",
    "S": "Sell",
    "A": "Award (free shares from the company)",
    "M": "Option exercise",
    "F": "Shares withheld for taxes",
    "G": "Gift",
    "D": "Sold back to the company",
    "C": "Conversion",
    "X": "Option exercise",
}


def extract_xml(full_text):
    """Find the XML part inside a full SEC filing text file.

    (Text in triple quotes right under "def" is a DOCSTRING: a
    description of what the function does.)

    The .txt file the SEC gives us has a header, then the XML between
    <ownershipDocument> and </ownershipDocument>. We cut out that piece.
    Returns None if it isn't there.
    """
    start = full_text.find("<ownershipDocument")
    end_tag = "</ownershipDocument>"
    end = full_text.find(end_tag)

    # .find() returns -1 when it can't find something.
    if start == -1 or end == -1:
        return None

    # full_text[a:b] is SLICING: the characters from position a up to b.
    return full_text[start : end + len(end_tag)]


def _text(element, path):
    """Get the text inside a tag, or None if the tag is missing or empty.

    (A name starting with _ means "only used inside this file".)
    """
    found = element.find(path)
    if found is None or found.text is None:
        return None
    text = found.text.strip()  # .strip() removes spaces and newlines at the ends
    if text == "":
        return None
    return text


def _number(element, path):
    """Like _text, but turns the text into a number (a float)."""
    text = _text(element, path)
    if text is None:
        return None
    # "try" means: attempt this, and if it crashes, run "except" instead.
    # float("abc") would crash, so we catch that and return None.
    try:
        return float(text)
    except ValueError:
        return None


def _is_true(element, path):
    """Form 4s write yes/no as "1", "true", "0" or "false". Turn that into True/False."""
    text = _text(element, path)
    return text is not None and text.lower() in ("1", "true")


def describe_role(relationship):
    """Turn the insider's relationship tags into a short label like "CEO, Director"."""
    if relationship is None:
        return "Insider"

    roles = []  # an empty LIST we'll add labels to
    if _is_true(relationship, "isOfficer"):
        # Officers have a title, like "Chief Executive Officer".
        title = _text(relationship, "officerTitle")
        roles.append(title if title else "Officer")
    if _is_true(relationship, "isDirector"):
        roles.append("Director")
    if _is_true(relationship, "isTenPercentOwner"):
        roles.append("10% Owner")
    if _is_true(relationship, "isOther"):
        other = _text(relationship, "otherText")
        roles.append(other if other else "Other")

    if len(roles) == 0:
        return "Insider"
    # ", ".join(list) glues the items together with ", " between them.
    return ", ".join(roles)


def _remove_namespaces(root):
    """A few filings label every tag with a long prefix like {http://...}issuer.
    This strips that so our simple paths like "issuer/issuerName" still work."""
    for element in root.iter():
        if "}" in element.tag:
            element.tag = element.tag.split("}", 1)[1]


def clean_ticker(raw):
    """Return a real stock ticker, or "" if the company isn't on the stock market.

    Private funds often write "NONE" or "N/A" where a ticker should be.
    """
    ticker = (raw or "").strip().upper()
    if ticker in ("NONE", "N/A", "NA", "NULL", "-"):
        return ""
    # .isalpha() is True only if every character is a letter.
    # Real tickers are letters, sometimes with a dot or dash (like BRK.B).
    if not ticker.replace(".", "").replace("-", "").isalpha():
        return ""
    return ticker


def parse_form4(xml_text):
    """Read Form 4 XML and return a LIST of trades (one dictionary per trade)."""
    root = ET.fromstring(xml_text)
    _remove_namespaces(root)

    # ----- Who is the company? -----
    # "or" here means: if the left side is None/empty, use the right side.
    company = _text(root, "issuer/issuerName") or "Unknown company"
    ticker = clean_ticker(_text(root, "issuer/issuerTradingSymbol"))

    # ----- Who is the insider? -----
    # Sometimes several people file one Form 4 together (e.g. a fund and
    # its manager). We list all names but count the trade only ONCE, so
    # we never double-count the money.
    owners = root.findall("reportingOwner")
    names = []
    for owner in owners:
        name = _text(owner, "reportingOwnerId/rptOwnerName")
        if name:
            names.append(name)
    insider = " & ".join(names) if names else "Unknown insider"
    role = describe_role(owners[0].find("reportingOwnerRelationship")) if owners else "Insider"

    # Was this trade planned months ahead (a "10b5-1 plan")?
    # Planned trades are automatic, so they tell you much less.
    planned_flag = _is_true(root, "aff10b5One")
    footnotes = " ".join(
        (footnote.text or "") for footnote in root.findall("footnotes/footnote")
    )

    # ----- The trades themselves -----
    trades = []
    for tx in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        code = _text(tx, "transactionCoding/transactionCode") or "?"
        shares = _number(tx, "transactionAmounts/transactionShares/value") or 0.0
        price = _number(tx, "transactionAmounts/transactionPricePerShare/value")

        # Value = shares x price. Some trades (gifts, awards) have no price,
        # so their value is unknown. We use None for "unknown", not 0.
        value = round(shares * price, 2) if price is not None else None

        trades.append(
            {
                "date": _text(tx, "transactionDate/value"),
                "company": company,
                "ticker": ticker,
                "insider": insider,
                "role": role,
                "code": code,
                "action": TRANSACTION_CODES.get(code, f"Other ({code})"),
                "shares": shares,
                "price": price,
                "value": value,
                "shares_after": _number(
                    tx, "postTransactionAmounts/sharesOwnedFollowingTransaction/value"
                ),
                "planned": planned_flag or "10b5-1" in footnotes,
            }
        )

    return trades

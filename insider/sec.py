# ============================================================
# sec.py: everything that downloads data from the SEC website
# ============================================================
#
# Rules the SEC sets for programs like ours:
#   1. Say who you are (MY_IDENTITY in settings.py).
#   2. Make no more than 10 requests per second.
# We follow both. Breaking them gets your internet address blocked.
#
# We also SAVE (cache) everything that never changes, like old filings,
# in a hidden folder called .cache. The second time you ask for the same
# thing, it loads instantly from your Mac instead of the internet.
# ============================================================

import datetime   # dates and times (comes with Python)
import hashlib    # turns text into a fixed-length code, used for cache file names
import json       # reads JSON data
import time       # lets us pause, to respect the speed limit
from pathlib import Path  # handles file and folder paths

import requests   # downloads web pages (installed with pip)

from insider.form4 import extract_xml, parse_form4
import settings  # we read settings.MY_IDENTITY each time, so the website can set it

CACHE_FOLDER = Path(".cache")
SECONDS_BETWEEN_REQUESTS = 0.12  # about 8 per second, safely under the limit of 10

# Remembers when we last asked the SEC for something.
# "global" lets a function change a variable that lives outside it.
_last_request_time = 0.0


class SecError(Exception):
    """Our own kind of error, with a message a human can act on.
    (A CLASS is a blueprint. This one says: "SecError is a kind of Exception".)"""


def check_identity():
    """Stop with a clear message if no real identity has been set."""
    identity = settings.MY_IDENTITY
    if "example.com" in identity or "@" not in identity:
        # "raise" stops what's happening and reports the error.
        raise SecError(
            "No identity set. On your Mac: put your name and email in MY_IDENTITY in settings.py. "
            'On Streamlit Cloud: add SEC_IDENTITY = "Your Name you@email.com" under '
            "the app's Settings -> Secrets. The SEC blocks programs that don't say who they are."
        )


def download(url, use_cache=True):
    """Download a web page as text. Returns None if the page doesn't exist (404)."""
    global _last_request_time

    # The cache file name is a code made from the URL, so every URL gets its own file.
    cache_file = CACHE_FOLDER / hashlib.sha256(url.encode()).hexdigest()
    if use_cache and cache_file.exists():
        return cache_file.read_text(encoding="utf-8")

    check_identity()

    # Wait if our last request was too recent (the speed limit).
    wait = SECONDS_BETWEEN_REQUESTS - (time.time() - _last_request_time)
    if wait > 0:
        time.sleep(wait)
    _last_request_time = time.time()

    response = requests.get(url, headers={"User-Agent": settings.MY_IDENTITY}, timeout=30)
    if response.status_code == 404:
        return None
    # For files that don't exist (like the list for a holiday), the SEC
    # answers 403 with an "AccessDenied" note instead of 404. Treat that as
    # "doesn't exist". (A REAL block looks different, and still raises an error below.)
    if response.status_code == 403 and "<Code>AccessDenied</Code>" in response.text:
        return None
    # Any other 403 means the SEC refused us, usually because of a missing or fake identity.
    if response.status_code == 403:
        raise SecError(
            "The SEC refused the download (error 403). Check that your identity "
            "is a real name and email."
        )
    response.raise_for_status()

    if use_cache:
        CACHE_FOLDER.mkdir(exist_ok=True)
        cache_file.write_text(response.text, encoding="utf-8")
    return response.text


def filing_page_link(txt_url):
    """Turn a filing's .txt address into the address of its normal web page,
    which is easier for humans to read."""
    # ".../data/320193/0001140361-26-049485.txt"
    #   -> ".../data/320193/000114036126049485/0001140361-26-049485-index.html"
    folder, file_name = txt_url.rsplit("/", 1)
    accession = file_name.replace(".txt", "")
    return f"{folder}/{accession.replace('-', '')}/{accession}-index.html"


def get_trades_from_filing(txt_url):
    """Download one Form 4 and return its list of trades.
    Filings never change after they're filed, so they're always cached."""
    text = download(txt_url)
    if text is None:
        return []
    xml_text = extract_xml(text)
    if xml_text is None:
        return []
    try:
        trades = parse_form4(xml_text)
    except Exception:
        # A handful of filings are broken. Skip them instead of crashing.
        return []
    for trade in trades:
        trade["link"] = filing_page_link(txt_url)
    return trades


# ---------- Looking up a company by ticker ----------

def get_ticker_to_cik():
    """Return a dictionary like {"AAPL": 320193, "TSLA": 1318605, ...}."""
    text = download("https://www.sec.gov/files/company_tickers.json")
    data = json.loads(text)
    # The SEC's file looks like {"0": {"ticker": "AAPL", "cik_str": 320193, ...}, ...}.
    # This is a DICTIONARY COMPREHENSION: a one-line loop that builds a dictionary.
    return {row["ticker"].upper(): row["cik_str"] for row in data.values()}


def get_company_form4_urls(cik, how_many=20):
    """Return links to a company's most recent Form 4 filings."""
    url = f"https://data.sec.gov/submissions/CIK{str(cik).zfill(10)}.json"
    # This list changes every day, so we don't cache it.
    data = json.loads(download(url, use_cache=False))
    recent = data["filings"]["recent"]

    urls = []
    # zip() walks through several lists side by side.
    for form, accession in zip(recent["form"], recent["accessionNumber"]):
        if form == "4":
            urls.append(f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession}.txt")
            if len(urls) == how_many:
                break
    return urls


def get_company_trades(cik, how_many_filings=20):
    """All trades from a company's most recent Form 4 filings."""
    trades = []
    for url in get_company_form4_urls(cik, how_many_filings):
        # .extend adds every item from one list onto another.
        trades.extend(get_trades_from_filing(url))
    return trades


# ---------- Scanning the whole market ----------

def get_form4_urls_for_day(day):
    """Return links to EVERY Form 4 filed on one day, across all companies.

    The SEC publishes a daily list of all filings (a "daily index").
    Returns None if there's no list for that day (weekends, holidays, or
    today before the SEC has published it).
    """
    quarter = (day.month - 1) // 3 + 1  # months 1-3 -> 1, 4-6 -> 2, etc.  (// divides, dropping the remainder)
    url = (
        "https://www.sec.gov/Archives/edgar/daily-index/"
        f"{day.year}/QTR{quarter}/form.{day.strftime('%Y%m%d')}.idx"
    )
    # Only cache days that are fully over.
    text = download(url, use_cache=day < datetime.date.today())
    if text is None:
        return None

    # Each filing is listed several times: once under the company and once
    # under EACH person who filed it. They all share one "accession number"
    # (the filing's ID, the end of the file name), so we keep one link per ID.
    urls_by_id = {}
    for line in text.splitlines():
        # Each line starts with the form type. "4 " means a Form 4.
        # (A "4/A" is a correction; we skip those to keep things simple.)
        if line.startswith("4 "):
            # The file name is the last word on the line,
            # like "edgar/data/320193/0001140361-26-049485.txt".
            file_name = line.split()[-1]
            filing_id = file_name.rsplit("/", 1)[-1]
            if filing_id not in urls_by_id:
                urls_by_id[filing_id] = "https://www.sec.gov/Archives/" + file_name

    return list(urls_by_id.values())


def get_recent_form4_urls(days=1, today=None):
    """Form 4 links for the last `days` days that have a published list."""
    day = today or datetime.date.today()
    urls = []
    days_found = 0
    days_checked = 0
    # Walk backwards one day at a time, skipping weekends and holidays.
    while days_found < days and days_checked < days + 10:
        day_urls = get_form4_urls_for_day(day)
        if day_urls is not None:
            urls.extend(day_urls)
            days_found += 1  # same as: days_found = days_found + 1
        day = day - datetime.timedelta(days=1)
        days_checked += 1
    return urls


def get_recent_trades(days=1, on_progress=None):
    """Download and read every Form 4 from the last `days` days.

    The first scan of a day downloads ~800 filings and takes a couple of
    minutes. After that they're cached, so it's quick.

    on_progress is an optional function we call as we go, so the website
    can show a progress bar: on_progress(done, total).
    """
    urls = get_recent_form4_urls(days)
    trades = []
    # enumerate() gives each item a number too: (0, first), (1, second), ...
    for number, url in enumerate(urls):
        trades.extend(get_trades_from_filing(url))
        if on_progress:
            on_progress(number + 1, len(urls))
    return trades

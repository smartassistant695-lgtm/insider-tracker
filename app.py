# ============================================================
# app.py: the website version
# ============================================================
#
# Run it with:   streamlit run app.py
# Your browser opens a page at http://localhost:8501
# ("localhost" means: this website only runs on your own Mac.)
#
# Streamlit turns a normal Python script into a web page. Every time
# you click something, it re-runs this file from top to bottom.
# st.title(...), st.write(...) and so on each add something to the page.
# ============================================================

import datetime         # the current date and hour
import threading        # lets visitors take turns (see shared_scans)

import pandas as pd      # pandas makes tables ("DataFrames")
import streamlit as st   # streamlit makes the web page

from insider.analysis import (big_buys, find_clusters, group_by_section, merge_duplicate_trades,
                              money, post_draft)
from insider.sec import get_company_trades, get_recent_trades, get_ticker_to_cik
import settings
from settings import DAYS_TO_SCAN, MIN_BUY_VALUE

st.set_page_config(page_title="Insider Tracker", page_icon="📈", layout="wide")

# On Streamlit Cloud, your name and email live in the app's "Secrets" box
# (so they're not in the public code). st.secrets reads them.
try:
    if "SEC_IDENTITY" in st.secrets:
        settings.MY_IDENTITY = st.secrets["SEC_IDENTITY"]
except Exception:
    pass  # no secrets file at all (normal on your Mac) -> use settings.py
# A little extra styling that the colour settings can't do on their own.
# CSS is the language websites use for looks. st.markdown(..., unsafe_allow_html=True)
# lets us add some. Each rule is: WHICH THING { HOW IT LOOKS; }
st.markdown(
    """
    <style>
    /* A short red line under the big title */
    h1::after {
        content: ""; display: block; width: 72px; height: 4px;
        margin-top: 12px; background: #A8442F; border-radius: 2px;
    }
    /* Full-height numbers in headings (Playfair's default "0" looks like an "o") */
    h1, h2, h3, h4 { font-variant-numeric: lining-nums; }
    /* A red bar on the left of each section heading */
    h4 { border-left: 4px solid #A8442F; padding-left: 12px !important; }
    /* Big numbers (like "Open-market buys") in red */
    [data-testid="stMetricValue"] { color: #D0654E; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Insider Tracker")
st.caption("What company insiders are buying and selling, from public SEC Form 4 filings. "
           "Not financial advice.")


# @st.cache_resource creates something ONCE and SHARES it with every visitor.
# Here it's a dictionary where we keep finished scans, so the slow scan
# happens once for everybody instead of once per visitor.
@st.cache_resource
def shared_scans():
    # A Lock lets only one visitor run the scan at a time. If a second
    # person arrives mid-scan, they wait for it instead of starting another.
    return {"results": {}, "lock": threading.Lock()}


def load_market_trades(days):
    store = shared_scans()
    # The key includes the date and hour, so a fresh scan happens every hour
    # (only NEW filings are downloaded; older ones are saved on disk).
    key = (days, datetime.datetime.now().strftime("%Y-%m-%d %H"))

    if key not in store["results"]:
        with store["lock"]:  # wait here if someone else is scanning
            if key not in store["results"]:  # maybe they just finished it for us
                bar = st.progress(0.0, text="Reading today's insider filings...")

                # A function inside a function. It moves the progress bar.
                def update(done, total):
                    bar.progress(done / total, text=f"Reading filings: {done}/{total}")

                # "finally" runs whether the scan worked or failed,
                # so the bar always disappears.
                try:
                    store["results"][key] = get_recent_trades(days, on_progress=update)
                finally:
                    bar.empty()
    return store["results"][key]


# @st.cache_data remembers a function's answer for a while (ttl = seconds),
# so looking up the same ticker twice doesn't re-download it.
@st.cache_data(ttl=60 * 60, show_spinner="Loading company filings...")
def load_company_trades(ticker):
    lookup = get_ticker_to_cik()
    if ticker not in lookup:
        return None
    # Merge the same purchase reported by two filers, so nothing is counted twice.
    trades = merge_duplicate_trades(get_company_trades(lookup[ticker]))
    # Newest first. "or ''" puts trades with no date at the end.
    return sorted(trades, key=lambda t: t["date"] or "", reverse=True)


def trades_table(trades):
    """Turn a list of trade dictionaries into a nice table."""
    table = pd.DataFrame(trades)
    columns = ["date", "ticker", "company", "insider", "role", "action",
               "shares", "price", "value", "planned", "link"]
    return st.dataframe(
        table[columns],
        hide_index=True,
        width="stretch",
        column_config={
            "price": st.column_config.NumberColumn("price", format="$%.2f"),
            "value": st.column_config.NumberColumn("value", format="$%,.0f"),
            "shares": st.column_config.NumberColumn("shares", format="%,.0f"),
            "planned": st.column_config.CheckboxColumn("pre-planned?"),
            "link": st.column_config.LinkColumn("filing", display_text="open"),
        },
    )


# A one-line explanation under each section heading.
SECTION_NOTES = {
    "Top executives": "CEOs, CFOs, presidents, chairs and founders. They know the business best.",
    "Board directors": "Board members who oversee the company.",
    "Big investors (10%+ owners)": "Funds and people who own at least 10% of the company.",
    "Other insiders": "Vice presidents and other officers.",
}


# A switch across the top of the page. Unlike tabs, only the view you pick
# runs, so looking up a company never waits for the big market scan.
view = st.radio("View", ["Big buys (all companies)", "Look up a company"],
                horizontal=True, label_visibility="collapsed")

if view == "Big buys (all companies)":
    col1, col2 = st.columns(2)
    days = col1.number_input("Trading days to scan", 1, 5, DAYS_TO_SCAN)
    min_value = col2.number_input("Minimum buy size ($)", 0, 100_000_000, MIN_BUY_VALUE, step=25_000)
    hide_planned = st.checkbox("Hide pre-planned (10b5-1) trades", value=True)
    st.caption("The first scan each day reads ~800 SEC filings and takes a few minutes. "
               "After that it's fast for everyone.")

    # If anything goes wrong, show the reason on the page instead of a blank screen.
    try:
        trades = load_market_trades(days)
    except Exception as error:
        st.error(f"Couldn't load the filings. {error}")
        st.stop()  # stop drawing the rest of the page
    buys = big_buys(trades, min_value)
    if hide_planned:
        buys = [t for t in buys if not t["planned"]]

    # :red[...] is Streamlit's way to colour words. It uses redColor from config.toml.
    st.subheader(f":red[{len(buys)}] big insider buys")
    if buys:
        # One section per kind of insider, each with its own table.
        for section, section_buys in group_by_section(buys).items():
            # .items() gives (key, value) pairs: here (section name, its trades).
            st.markdown(f"#### {section} · :red[{len(section_buys)}]")
            st.caption(SECTION_NOTES[section])
            if section_buys:
                trades_table(section_buys)
            else:
                st.write("None in this period.")

        st.subheader("Draft Instagram post")
        # A dropdown to pick which buy to write a post about.
        labels = [f"{t['ticker']} · {money(t['value'])} · {t['insider']}" for t in buys]
        picked = st.selectbox("Pick a buy", range(len(buys)), format_func=lambda i: labels[i])
        st.text_area("Caption (check the filing before posting!)", post_draft(buys[picked]), height=330)
    else:
        st.info("No buys this big. Try a lower minimum or more days.")

    st.subheader("Cluster buys")
    st.caption("Two or more different insiders buying the same stock.")
    clusters = find_clusters(trades)
    if clusters:
        st.dataframe(
            pd.DataFrame([
                {"ticker": c["ticker"], "company": c["company"],
                 "insiders": len(c["insiders"]), "who": ", ".join(c["insiders"]),
                 "total": money(c["total_value"])}
                for c in clusters
            ]),
            hide_index=True, width="stretch",
        )
    else:
        st.info("No cluster buys in this period.")

else:
    ticker = st.text_input("Ticker", placeholder="e.g. TSLA").strip().upper()
    if ticker:
        try:
            company_trades = load_company_trades(ticker)
        except Exception as error:
            st.error(f"Couldn't load the filings. {error}")
            st.stop()
        if company_trades is None:
            st.error(f"Couldn't find {ticker}. Check the spelling.")
        elif not company_trades:
            st.info("No recent Form 4 trades found.")
        else:
            buys_total = sum(t["value"] for t in company_trades if t["code"] == "P" and t["value"])
            sells_total = sum(t["value"] for t in company_trades if t["code"] == "S" and t["value"])
            a, b = st.columns(2)
            a.metric("Open-market buys", money(buys_total))
            b.metric("Open-market sells", money(sells_total))
            trades_table(company_trades)

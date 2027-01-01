# ============================================================
# tracker.py: the command-line version (runs in Terminal)
# ============================================================
#
# Two ways to use it:
#   python3 tracker.py          -> big insider BUYS across ALL companies
#   python3 tracker.py TSLA     -> recent insider trades at one company
# ============================================================

# sys gives us sys.argv: the words typed after "python3" in Terminal.
# For "python3 tracker.py TSLA", sys.argv is ["tracker.py", "TSLA"].
import sys

from insider.analysis import (big_buys, find_clusters, group_by_section, merge_duplicate_trades,
                              money, post_draft)
from insider.sec import SecError, get_company_trades, get_recent_trades, get_ticker_to_cik
from settings import DAYS_TO_SCAN, MIN_BUY_VALUE


def show_progress(done, total):
    # "\r" jumps back to the start of the line, so the number updates in place
    # instead of printing 800 lines. end="" means "don't start a new line".
    print(f"\rReading filings: {done}/{total}", end="", flush=True)


def scan_market():
    print(f"Scanning every insider filing from the last {DAYS_TO_SCAN} trading day(s)...")
    trades = get_recent_trades(DAYS_TO_SCAN, on_progress=show_progress)
    print()  # finish the progress line

    buys = big_buys(trades, MIN_BUY_VALUE)
    print(f"\nBIG INSIDER BUYS (at least {money(MIN_BUY_VALUE)})")
    print("=" * 60)
    if not buys:
        print("None found. Try lowering MIN_BUY_VALUE in settings.py.")

    for section, section_buys in group_by_section(buys).items():
        if not section_buys:
            continue  # skip empty sections
        print(f"\n--- {section} ({len(section_buys)}) ---")
        for trade in section_buys:
            planned = "  (pre-planned)" if trade["planned"] else ""
            # :<6 means "pad to 6 characters wide", so the columns line up.
            print(f"{trade['ticker']:<6} {money(trade['value']):>14}  "
                  f"{trade['insider']} ({trade['role']}){planned}")
            print(f"       {trade['date']}  {trade['link']}")

    clusters = find_clusters(trades)
    print("\nCLUSTER BUYS (2+ different insiders buying the same stock)")
    print("=" * 60)
    if not clusters:
        print("None found in this period.")
    for cluster in clusters:
        print(f"{cluster['ticker']:<6} {money(cluster['total_value']):>14}  "
              f"{len(cluster['insiders'])} insiders: {', '.join(cluster['insiders'])}")

    if buys:
        print("\nDRAFT POST FOR THE BIGGEST BUY (check the filing before posting!)")
        print("=" * 60)
        print(post_draft(buys[0]))


def show_company(ticker):
    ticker = ticker.upper()
    lookup = get_ticker_to_cik()
    if ticker not in lookup:
        print(f"Couldn't find the ticker {ticker}. Check the spelling.")
        return

    # Merge the same purchase reported by two filers, so nothing is counted twice.
    trades = merge_duplicate_trades(get_company_trades(lookup[ticker]))
    print(f"\nRECENT INSIDER TRADES AT {ticker}")
    print("=" * 60)
    if not trades:
        print("No recent Form 4 trades found.")
    for trade in trades:
        planned = " (pre-planned)" if trade["planned"] else ""
        print(f"{trade['date']}  {trade['action'][:22]:<22} {money(trade['value']):>14}  "
              f"{trade['insider']}{planned}")


# This line means: only run the code below when THIS file is run directly
# (python3 tracker.py), not when another file imports it.
if __name__ == "__main__":
    # try/except catches our SecError and prints just the helpful message.
    try:
        if len(sys.argv) > 1:
            show_company(sys.argv[1])
        else:
            scan_market()
    except SecError as error:
        print(f"\nProblem: {error}")

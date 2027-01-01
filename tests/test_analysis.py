# ============================================================
# Tests for analysis.py, using small made-up trades
# ============================================================

import datetime

from insider.analysis import big_buys, find_clusters, merge_duplicate_trades, money, post_draft

# Tests pretend "today" is always this date, so they never change
# answers as real time passes.
TODAY = datetime.date(2026, 12, 27)


def make_trade(**changes):
    """A normal-looking buy. Pass changes like make_trade(value=5) to tweak it.

    **changes collects any named arguments into a dictionary.
    """
    trade = {
        "date": "2026-12-22", "company": "Example Corp", "ticker": "EXM",
        "insider": "Jane Doe", "role": "CEO", "code": "P", "action": "Buy",
        "shares": 1000.0, "price": 200.0, "value": 200000.0,
        "shares_after": 5000.0, "planned": False, "link": "filing-1",
    }
    trade.update(changes)  # overwrite with any changes
    return trade


def test_big_buys_keeps_only_big_recent_open_market_buys():
    trades = [
        make_trade(shares=2500.0, value=500000.0, link="a"),
        make_trade(shares=250.0, value=50000.0, link="b"),   # too small
        make_trade(code="S", action="Sell", link="c"),       # a sale
        make_trade(ticker="", link="d"),                     # not on the stock market
        make_trade(date="2024-08-30", link="e"),             # too old
        make_trade(value=None, price=None, link="f"),        # unknown value
        make_trade(shares=1500.0, value=300000.0, insider="Bob", link="g"),
    ]
    buys = big_buys(trades, min_value=100000, today=TODAY)
    assert [b["value"] for b in buys] == [500000.0, 300000.0]  # biggest first


def test_same_purchase_reported_twice_is_counted_once():
    # Real case: a director and his fund both reported the SAME $8M buy.
    director = make_trade(insider="Director Dan", shares=2000000.0, price=4.0,
                          value=8000000.0, link="filing-A")
    fund = make_trade(insider="Big Fund LLC", shares=2000000.0, price=4.0,
                      value=8000000.0, link="filing-B")
    merged = merge_duplicate_trades([director, fund])
    assert len(merged) == 1
    assert merged[0]["value"] == 8000000.0
    assert merged[0]["insider"] == "Director Dan / Big Fund LLC"
    # ...so it is NOT a "cluster" of two people.
    assert find_clusters([director, fund], today=TODAY) == []


def test_identical_rows_in_one_filing_stay_separate():
    # Two identical buys in the SAME filing (e.g. two accounts) are two real trades.
    one = make_trade(link="same-filing")
    two = make_trade(link="same-filing")
    assert len(merge_duplicate_trades([one, two])) == 2


def test_cluster_needs_two_different_insiders():
    trades = [
        make_trade(insider="Ann", value=100000.0, shares=500.0, link="1"),
        make_trade(insider="Ann", value=50000.0, shares=250.0, link="2"),
        make_trade(insider="Ben", value=25000.0, shares=125.0, link="3"),
        make_trade(ticker="SOLO", insider="Cat", link="4"),  # only one person
    ]
    clusters = find_clusters(trades, today=TODAY)
    assert len(clusters) == 1
    assert clusters[0]["ticker"] == "EXM"
    assert clusters[0]["insiders"] == ["Ann", "Ben"]
    assert clusters[0]["total_value"] == 175000.0


def test_money_format():
    assert money(1234567.8) == "$1,234,568"
    assert money(None) == "unknown"


def test_post_draft_has_the_key_facts_and_disclaimer():
    text = post_draft(make_trade())
    assert "$EXM" in text
    assert "Jane Doe (CEO)" in text
    assert "1,000 shares" in text
    assert "$200.00" in text
    assert "$200,000" in text
    assert "Not financial advice" in text


def test_sections_from_real_job_titles():
    from insider.analysis import section_for

    def section(role):
        return section_for(make_trade(role=role))

    # These titles are copied from real filings.
    assert section("CEO, Co-Founder, Director, 10% Owner") == "Top executives"
    assert section("Director; CEO, Director") == "Top executives"
    assert section("Chairman, President, and CEO, Director") == "Top executives"
    assert section("Chief Technology Officer, Director") == "Top executives"
    assert section("President, Director") == "Top executives"
    assert section("Director, 10% Owner") == "Board directors"
    assert section("Director") == "Board directors"
    assert section("10% Owner") == "Big investors (10%+ owners)"
    assert section("Vice President") == "Other insiders"   # a VP is not the President
    assert section("VP") == "Other insiders"
    assert section("See Explanation of Responses") == "Other insiders"


def test_group_by_section_keeps_every_section():
    from insider.analysis import SECTIONS, group_by_section

    groups = group_by_section([make_trade(role="CEO"), make_trade(role="10% Owner")])
    assert list(groups) == SECTIONS  # all sections, in order, even empty ones
    assert len(groups["Top executives"]) == 1
    assert len(groups["Big investors (10%+ owners)"]) == 1
    assert groups["Board directors"] == []

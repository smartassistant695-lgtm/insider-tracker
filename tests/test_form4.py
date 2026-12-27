# ============================================================
# Tests for form4.py, using two REAL filings saved in tests/samples/
#
# Run all tests with:   pytest
# pytest finds every function whose name starts with "test_" and runs it.
# "assert X" means: X must be True, or the test FAILS and shows you why.
# ============================================================

from pathlib import Path

from insider.form4 import clean_ticker, extract_xml, parse_form4

SAMPLES = Path(__file__).parent / "samples"


def load_trades(file_name):
    text = (SAMPLES / file_name).read_text(encoding="utf-8")
    return parse_form4(extract_xml(text))


def test_apple_planned_sale():
    trades = load_trades("apple_sale.txt")
    assert len(trades) == 1
    trade = trades[0]
    assert trade["ticker"] == "AAPL"
    assert trade["company"] == "Apple Inc."
    assert trade["insider"] == "Newstead Jennifer"
    assert trade["role"] == "SVP, GC and Government Affairs"
    assert trade["code"] == "S"
    assert trade["action"] == "Sell"
    assert trade["shares"] == 2480
    assert trade["price"] == 345.04
    assert trade["value"] == 855699.20  # 2,480 x $345.04
    assert trade["shares_after"] == 27016
    assert trade["planned"] is True  # sold under a 10b5-1 plan
    assert trade["date"] == "2026-12-22"


def test_jushi_ceo_buy():
    trades = load_trades("jush_buy.txt")
    # The filing also lists shares the CEO already HOLDS (not trades).
    # Only the one real purchase should come out.
    assert len(trades) == 1
    trade = trades[0]
    assert trade["ticker"] == "JUSH"
    assert trade["code"] == "P"
    assert trade["action"] == "Buy"
    assert trade["role"] == "Chief Executive Officer, Director, 10% Owner"
    assert trade["shares"] == 500000
    assert trade["price"] == 0.246
    assert trade["value"] == 123000.00
    assert trade["planned"] is False


def test_extract_xml_returns_none_when_missing():
    assert extract_xml("this is not a Form 4") is None


def test_clean_ticker():
    assert clean_ticker("aapl") == "AAPL"
    assert clean_ticker("BRK.B") == "BRK.B"
    assert clean_ticker("NONE") == ""   # private funds write NONE
    assert clean_ticker("N/A") == ""
    assert clean_ticker(None) == ""
    assert clean_ticker("") == ""


def test_trade_without_price_has_unknown_value():
    xml = """
    <ownershipDocument>
      <issuer><issuerName>Gift Co</issuerName><issuerTradingSymbol>GIFT</issuerTradingSymbol></issuer>
      <reportingOwner>
        <reportingOwnerId><rptOwnerName>Someone</rptOwnerName></reportingOwnerId>
        <reportingOwnerRelationship><isDirector>1</isDirector></reportingOwnerRelationship>
      </reportingOwner>
      <nonDerivativeTable>
        <nonDerivativeTransaction>
          <transactionDate><value>2026-12-01</value></transactionDate>
          <transactionCoding><transactionCode>G</transactionCode></transactionCoding>
          <transactionAmounts><transactionShares><value>100</value></transactionShares></transactionAmounts>
        </nonDerivativeTransaction>
      </nonDerivativeTable>
    </ownershipDocument>
    """
    trade = parse_form4(xml)[0]
    assert trade["action"] == "Gift"
    assert trade["price"] is None
    assert trade["value"] is None  # unknown, NOT $0
    assert trade["role"] == "Director"

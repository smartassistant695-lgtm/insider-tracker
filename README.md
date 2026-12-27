# Insider Tracker

Tracks when company insiders (CEOs, directors, big owners) **buy** their own
company's stock, using free public SEC Form 4 filings. It finds:

- **Big buys:** open-market purchases above a dollar amount you choose
- **Cluster buys:** two or more different insiders buying the same stock
- **Draft Instagram captions** for any buy (always check the filing first!)
- **Any company's** recent insider trades, by ticker

It costs $0 to run. Not financial advice.

## Set it up on a Mac (first time only)

Open the **Terminal** app and run these one line at a time:

```bash
git clone https://github.com/smartassistant695-lgtm/insider-tracker.git
cd insider-tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If your Mac asks to install "developer tools", click Install, then run the line again.

Then open **`settings.py`** and put your own name and email in `MY_IDENTITY`.
The SEC blocks programs that don't say who they are.

## Run it

Every time you open a new Terminal window, first run:

```bash
cd insider-tracker
source .venv/bin/activate
```

Then pick one:

| Command | What it does |
| --- | --- |
| `streamlit run app.py` | Opens the website in your browser |
| `python3 tracker.py` | Big buys across all companies, in Terminal |
| `python3 tracker.py TSLA` | Recent insider trades at one company |
| `pytest` | Runs the tests (checks the maths is right) |

The first scan of a day reads about 800 filings and takes a few minutes
(the SEC allows ~10 downloads per second). After that it's saved on your Mac
in a hidden `.cache` folder, so it's quick.

To stop the website, click the Terminal window and press **Control + C**.

## How the code is organised

Read the files in this order. Every line has a comment explaining it.

| File | What it does |
| --- | --- |
| `step1_latest_filings.py` | The simplest version: lists one company's Form 4s. Start here. |
| `settings.py` | Your identity and the "big buy" size |
| `insider/form4.py` | Reads one filing's XML and pulls out each trade |
| `insider/sec.py` | Downloads from the SEC (with speed limit and saved copies) |
| `insider/analysis.py` | Picks the interesting trades: big buys, clusters, post drafts |
| `tracker.py` | The Terminal version |
| `app.py` | The website version (Streamlit) |
| `tests/` | Checks using two real filings saved in `tests/samples/` |

## Things the tracker handles for you

- **Only open-market buys (code P) count.** Awards, option exercises and
  tax withholding are paperwork, not decisions.
- **Pre-planned trades are flagged.** Trades under a "10b5-1 plan" were
  scheduled months ahead, so they say much less.
- **The same purchase reported twice is counted once.** For example, a
  director and the fund he works for can both report one $8M buy.
- **Private funds are skipped.** Companies with no real ticker ("NONE", "N/A")
  aren't on the stock market.
- **Late filings of old trades are skipped.** Trades over 30 days old aren't news.

## Before you post anything

1. Click **open** and check the numbers against the real filing.
2. Never say "buy this". Report what happened.
3. Keep "Not financial advice" in your bio and captions.

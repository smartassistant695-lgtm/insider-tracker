# Insider Tracker

A Python project that tracks when company insiders (CEOs, directors, big owners)
buy or sell their own company's stock, using free public data from the SEC.

Built step by step while learning Python.

## How to run it on a Mac

Open the **Terminal** app and run these one at a time.

1. Download the project (only the first time):

   ```bash
   git clone https://github.com/smartassistant695-lgtm/insider-tracker.git
   cd insider-tracker
   ```

2. Make a private Python space for this project and turn it on:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   You'll see `(.venv)` at the start of the line. Every time you open a new
   Terminal window, `cd insider-tracker` and run `source .venv/bin/activate` again.

3. Install the toolboxes the project needs:

   ```bash
   pip install -r requirements.txt
   ```

4. Open `step1_latest_filings.py` and put your own name and email in
   `MY_IDENTITY` (the SEC requires it).

5. Run it:

   ```bash
   python3 step1_latest_filings.py
   ```

## Steps

| Step | File | What it adds |
| --- | --- | --- |
| 1 | `step1_latest_filings.py` | Lists a company's latest Form 4 filings |

Not financial advice. Data comes from public SEC filings.

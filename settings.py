# ============================================================
# SETTINGS: the one file you need to edit before running anything
# ============================================================

# The SEC requires every program to say who is downloading its data,
# with a name and an email. Without this, the SEC blocks your requests.
# PUT YOUR OWN NAME AND EMAIL HERE (a parent's email is fine).
MY_IDENTITY = "Your Name your.email@example.com"

# (Advanced, ignore for now: if a computer has a setting called SEC_IDENTITY,
# use that instead. Handy for testing without editing this file.)
import os
MY_IDENTITY = os.environ.get("SEC_IDENTITY", MY_IDENTITY)

# A purchase must be worth at least this many dollars to count as "big".
# Small buys ($5,000) are noise. Big buys ($100,000+) get attention.
MIN_BUY_VALUE = 100_000  # the _ is just a readable comma: 100,000

# How many past trading days the market-wide scan looks at.
DAYS_TO_SCAN = 1

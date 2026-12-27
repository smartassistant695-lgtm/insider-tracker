# ============================================================
# STEP 1: Show the latest insider filings for one company
# ============================================================
#
# What this program does:
#   1. Asks the SEC (the US government agency that tracks stocks)
#      for the list of everything a company has filed recently.
#   2. Keeps only "Form 4" filings. A Form 4 is the report an
#      insider (CEO, director, big owner) MUST file within 2 business
#      days of buying or selling their company's stock.
#   3. Prints the date and a link for each one.
#
# Lines starting with # are COMMENTS. Python ignores them.
# They're notes for humans (you!).
# ============================================================


# "import" loads a toolbox someone else wrote, so we don't have to.
# "requests" is a toolbox for downloading things from the internet.
import requests


# ---------- SETTINGS (things you can change) ----------

# The SEC asks every program to say who it is, with a name and email.
# If you skip this, the SEC blocks you. PUT YOUR OWN NAME AND EMAIL HERE.
# (A parent's email is fine.)
MY_IDENTITY = "Your Name your.email@example.com"

# Every company has an ID number at the SEC called a "CIK".
# 320193 is Apple. Try others later:
#   Tesla = 1318605    Nvidia = 1045810    Microsoft = 789019
COMPANY_CIK = 320193

# How many filings to show at most.
HOW_MANY = 10


# ---------- FUNCTIONS (reusable mini-programs) ----------

# "def" creates a function. This one takes a CIK number and gives back
# ("returns") everything the SEC knows about that company's filings.
def get_company_filings(cik):
    # The SEC wants the CIK padded to 10 digits with zeros in front.
    # str(cik) turns the number into text, .zfill(10) adds the zeros.
    # 320193 -> "0000320193"
    padded_cik = str(cik).zfill(10)

    # An f-string (the f before the quotes) lets us put variables
    # inside text using {curly brackets}.
    url = f"https://data.sec.gov/submissions/CIK{padded_cik}.json"

    # Download the page. "headers" is extra info we send with our request;
    # here, it's our identity, which the SEC requires.
    response = requests.get(url, headers={"User-Agent": MY_IDENTITY})

    # If something went wrong (like a 403 "forbidden" or 404 "not found"),
    # stop the program and show the error instead of continuing with bad data.
    response.raise_for_status()

    # The SEC sends back JSON, a common text format for data.
    # .json() converts it into a Python dictionary we can use.
    return response.json()


# This function builds the web link to a single filing.
def make_filing_link(cik, accession_number, document):
    # Accession numbers look like "0000320193-24-000123".
    # In the link, the dashes must be removed: .replace("-", "")
    folder = accession_number.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/{document}"


# ---------- MAIN PROGRAM (runs top to bottom) ----------

data = get_company_filings(COMPANY_CIK)

# "data" is a dictionary: like a real dictionary, you look things up
# by a key word. data["name"] gives the company name.
company_name = data["name"]
print(f"Latest insider filings (Form 4) for {company_name}")
print("-" * 50)  # "-" * 50 means: 50 dashes in a row

# The recent filings live inside data["filings"]["recent"].
# The SEC stores them as several LISTS lined up side by side:
#   forms[0], dates[0], numbers[0], docs[0]  -> all about filing #0
#   forms[1], dates[1], numbers[1], docs[1]  -> all about filing #1
recent = data["filings"]["recent"]
forms = recent["form"]
dates = recent["filingDate"]
accession_numbers = recent["accessionNumber"]
documents = recent["primaryDocument"]

# A counter so we know when we've shown enough.
shown = 0

# "for i in range(len(forms))" means: repeat the indented code once
# for each filing, with i = 0, then 1, then 2, ... up to the last one.
for i in range(len(forms)):

    # "if" only runs the indented code when the condition is True.
    # == means "is equal to" (one = would mean "store a value").
    if forms[i] == "4":
        link = make_filing_link(COMPANY_CIK, accession_numbers[i], documents[i])
        print(f"{dates[i]}  {link}")

        shown = shown + 1  # add 1 to the counter

        # "break" exits the loop early once we've shown enough.
        if shown == HOW_MANY:
            break

# If the loop finished and we never found a Form 4, say so.
if shown == 0:
    print("No recent Form 4 filings found for this company.")

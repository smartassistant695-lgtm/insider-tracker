# pytest reads this file automatically before running tests.
# These two lines let the tests import our code (insider/, settings.py)
# from the main project folder.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

"""Paths and fixed facts shared by every script. Run the scripts from any folder."""

from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT / "data" / "raw"
RAW_XLSX = RAW_DIR / "subscription data with customer ARR.xlsx"
RAW_SHA256 = "236c9c9e22b235120249d57b137b5dcdbf55c465286596e1da6784346a229062"
RAW_ROWS = 8_259

# The course's own finished summary table, used as a third, outside check.
PUBLISHED_XLSX = RAW_DIR / "customer ARR trend - Summary table with retention rates - completed.xlsx"
PUBLISHED_SHA256 = "2e24c9a2cc3e36a2e11872f5a330c4f04838a8ed158f26020b2d61901512133a"

PROCESSED = PROJECT / "data" / "processed"
ANSWER_KEY_DIR = PROJECT / "data" / "answer_key"
REPORTS = PROJECT / "reports"
WORKBOOK_DIR = PROJECT / "workbook"

# ARR is measured on January 1 of each year. The waterfall runs from one January 1 to the next.
SNAPSHOT_YEARS = list(range(2018, 2025))
WATERFALL_YEARS = SNAPSHOT_YEARS[:-1]
# Monthly snapshots for the trend line: first of each month until the extract ends (last start Aug 2024).
FIRST_MONTH, LAST_MONTH = (2018, 1), (2024, 8)


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check_raw():
    """Stop unless the raw files are the exact ones the project was built on."""
    for path, expected in ((RAW_XLSX, RAW_SHA256), (PUBLISHED_XLSX, PUBLISHED_SHA256)):
        if not path.exists():
            raise SystemExit(f"Missing {path.name}. See docs/02_data_sources.md for where it comes from.")
        if sha256(path) != expected:
            raise SystemExit(f"{path.name} is not the file this project was built on (checksum differs).")

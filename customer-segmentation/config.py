
from pathlib import Path

# Get the root directory of our project
BASE_DIR = Path(__file__).resolve().parent

# Data directories
DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = DATA_DIR / "output"

# Storage file paths
SOURCE_RECORDS_FILE = PROCESSED_DIR / "source_records.json"
GOLDEN_PROFILES_FILE = PROCESSED_DIR / "golden_profiles.json"
CONSENT_HISTORY_FILE = PROCESSED_DIR / "consent_history.json"
IDENTITY_LINKS_FILE = PROCESSED_DIR / "identity_links.json"
PROBABILISTIC_MATCHES_FILE = PROCESSED_DIR / "probabilistic_matches.json"
MERGE_AUDIT_FILE = PROCESSED_DIR / "merge_audit.json"
SEGMENT_DEFINITIONS_FILE = PROCESSED_DIR / "segment_definitions.json"

# Keeping common settings in one place instead of repeating them throughout our application
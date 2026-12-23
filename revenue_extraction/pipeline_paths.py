"""DART extraction paths. No datasets are read on import."""
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CODE_DIR.parent
EXPERIMENTS = PROJECT_ROOT / "experiments" / "segments"
SEGMENTS = EXPERIMENTS  # Historical scripts use this for fixtures and exports.
DATA = PROJECT_ROOT / "data"
DART_ARCHIVE = DATA / "dart_xml_20261212"
DART_XML = DART_ARCHIVE / "main"
LEGACY_INPUT = DATA / "legacy_input"
XBRL_NOTES = DATA / "xbrl" / "notes.zip"
RESULTS = EXPERIMENTS / "results"
CANDIDATES = RESULTS / "all_table_candidates"
PIPELINE33 = CANDIDATES / "pipeline33"
BASELINE33 = PIPELINE33 / "cj_flow_v1"
DETAIL_CSV = CANDIDATES / "detail33_export" / "dart_revenue_detail_33.csv"

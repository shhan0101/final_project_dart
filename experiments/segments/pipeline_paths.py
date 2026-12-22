"""DART extraction paths. No datasets are read on import."""
from pathlib import Path

SEGMENTS = Path(__file__).resolve().parent
DATA = SEGMENTS.parents[1] / "data"
DART_ARCHIVE = DATA / "dart_xml_20261212"
DART_XML = DART_ARCHIVE / "main"
LEGACY_INPUT = DATA / "legacy_input"
XBRL_NOTES = DATA / "xbrl" / "notes.zip"
RESULTS = SEGMENTS / "results"
CANDIDATES = RESULTS / "all_table_candidates"
PIPELINE33 = CANDIDATES / "pipeline33"
BASELINE33 = PIPELINE33 / "cj_flow_v1"
DETAIL_CSV = CANDIDATES / "detail33_export" / "dart_revenue_detail_33.csv"

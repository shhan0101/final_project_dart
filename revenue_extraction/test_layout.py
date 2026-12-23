"""Verify the extraction boundary without opening datasets or credentials."""
import unittest
from pathlib import Path

import pipeline_paths as paths


class LayoutTest(unittest.TestCase):
    def test_code_and_storage(self):
        code = Path(__file__).resolve().parent
        legacy = code.parent / "experiments" / "segments"
        self.assertEqual(paths.CODE_DIR, code)
        self.assertEqual(paths.DART_XML, code.parent / "data/dart_xml_20261212/main")
        self.assertEqual(paths.PIPELINE33, legacy / "results/all_table_candidates/pipeline33")
        for name in ("run_pipeline33", "batch33_start", "batch33_detail", "stage3",
                     "revenue_route", "dart_section_mcp"):
            self.assertTrue((code / (name + ".py")).is_file(), name)

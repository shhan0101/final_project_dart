from hashlib import sha256
import unittest

from .table_catalog import TableCatalog


def make(xml):
    data = xml.encode()
    return TableCatalog(data, sha256(data).hexdigest())


class CatalogTests(unittest.TestCase):
    def test_unit_context_and_paging(self):
        idx = make('<TABLE><TR><TD>(단위: 백만원)</TD></TR></TABLE>'
                   '<TABLE><TR><TH COLSPAN="2">품목</TH></TR>'
                   '<TR><TD>센서</TD><TD>32</TD></TR></TABLE>')
        self.assertEqual(idx.search_tables(limit=1)["next_cursor"], 1)
        self.assertEqual(idx.search_tables("센서")["tables"][0]["table"], "T2")
        self.assertEqual(idx.read_context("T2")["unit_source"], "T1")
        self.assertEqual(idx.read_table("T2", 2)["rows"], ["R2C1=센서 R2C2=32"])
        self.assertIsNone(idx.cards["T2"]["title"])
        self.assertEqual(idx.cards["T2"]["headers"], ["품목"])

    def test_nested_content_is_not_counted_twice(self):
        idx = make('<TABLE><TR><TD><TABLE><TR><TD>부품</TD></TR></TABLE></TD></TR></TABLE>'
                   '<TABLE><TR><TD>후속</TD></TR></TABLE>')
        self.assertEqual(list(idx.cards), ["T1", "N2", "T2"])
        self.assertEqual(idx.cards["N2"]["nested_in"], "T1")
        self.assertEqual(idx.search_tables("부품")["total"], 1)
        self.assertTrue(idx.cards["T1"]["has_children"])

    def test_integrity(self):
        with self.assertRaises(ValueError):
            TableCatalog(b"", "wrong")
        with self.assertRaises(ValueError):
            make("<TABLE>")

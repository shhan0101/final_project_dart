import unittest
from dataclasses import replace
from discontinued_gate import Cell, decide
from discontinued22 import bridges, CONT, GROSS, STOP


class TestFinalDecision(unittest.TestCase):
    def setUp(self):
        self.total = Cell("T1:R2C2", 900, 1, "statement")
        self.rows = [Cell("T2:R2C2", 650, 1), Cell("T2:R3C2", 400, 1),
                     Cell("T2:R4C2", -50, 1, "adjustment")]
        self.note = Cell("T3:R2C2", 100, 1, "revenue")
        self.adj = Cell("T2:R5C2", -100, 1, "deduct")
        self.proof = [(self.adj, {"kind": "조정열"})]

    def test_once_and_replay(self):
        first = decide(self.total, self.rows, [self.note], self.proof)
        self.assertEqual((first["action"], first["change"], first["after"]), ("deduct", -100, 0))
        second = decide(self.total, self.rows + [replace(self.adj, role="applied")],
                        [self.note], self.proof)
        self.assertEqual((second["action"], second["change"]), ("pass", 0))
        self.assertEqual(decide(self.total, self.rows, [self.note], self.proof,
                                already_applied=True)["action"], "hold")

    def test_member_is_removed_not_negated_twice(self):
        m = replace(self.adj, amount=100, role="member")
        rows = [replace(self.rows[0], amount=900), m]
        self.assertEqual(decide(self.total, rows, [self.note], [(m, "부문")])["action"], "exclude")
        self.assertEqual(decide(self.total, rows, [self.note], self.proof)["action"], "hold")

    def test_gap_alone_and_conflicts(self):
        for evidence, proposals in [
            ([self.note], []), ([], self.proof), ([self.note], self.proof * 2),
            ([self.note], [(self.adj, {})]), ([replace(self.note, role="profit")], self.proof),
            ([self.note, replace(self.note, amount=110)], self.proof),
            ([replace(self.note, ref=self.adj.ref)], self.proof),
            ([self.note], [(replace(self.adj, amount=100), "양수")]),
            ([self.note], [(replace(self.adj, ref=self.rows[0].ref), "중복")]),
        ]:
            with self.subTest(evidence=evidence, proposals=proposals):
                d = decide(self.total, self.rows, evidence, proposals)
                self.assertEqual((d["action"], d["change"]), ("hold", 0))

    def test_never_fill_residual(self):
        for n, action in [(901, "deduct"), (910, "hold"), (999, "pass"), (1050, "hold")]:
            r = decide(replace(self.total, amount=n), self.rows, [self.note], self.proof)
            self.assertEqual(r["action"], action)
            self.assertEqual(r["after"], 1000 - n + (-100 if action == "deduct" else 0))

    def test_duplicate_source(self):
        r = decide(self.total, self.rows + self.rows[:1], [self.note], self.proof)
        self.assertEqual(r["action"], "hold")

    def test_cross_requires_combined_axis_and_same_row(self):
        part = dict(table="T2", cell="R2C2", dims={CONT:GROSS}, won=1000, scale=1)
        gross = dict(part, table="T3")
        adj = dict(gross, cell="R2C3", dims={CONT:STOP}, won=-100)
        net = dict(gross, cell="R2C4", dims={}, won=900)
        facts = [gross, adj, net]
        self.assertEqual(len(bridges([part], facts, self.total)), 1)
        self.assertFalse(bridges([dict(part, dims={})], facts, self.total))
        self.assertFalse(bridges([part], [gross, adj, dict(net, cell="R3C4")], self.total))
        self.assertFalse(bridges([part], [gross, adj], self.total))
        self.assertFalse(bridges([part], [gross, adj], self.total, [dict(net, won=901)]))
        self.assertFalse(bridges([part], [gross, dict(adj, won=100), net], self.total))
        self.assertTrue(bridges([part], [gross, adj], self.total, [net])[0][1]["display_only"])

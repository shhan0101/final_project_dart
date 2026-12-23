import unittest
from axis828_reconcile import SEG, SC, OP, build_group, checked_bridge, source_rows

CODE = 'ifrs-full_Revenue'
ELIM = 'EliminationOfIntersegmentAmountsMember'


def fact(cell, amount, member=None, kind=OP, table='A'):
    dims = {SC:kind}
    if member:
        dims[SEG] = member
    return dict(table=table, cell=cell, won=amount, scale=1, code=CODE,
                ctx=str(dims), dims=dims, neg='N')


class ReconciliationTest(unittest.TestCase):
    def setUp(self):
        self.parts = [fact('1',60,'One'),fact('2',40,'Two')]
        self.bridge = [fact('1',100,table='B'),fact('2',-10,kind=ELIM,table='B')]

    def group(self, extra, local=None):
        rows = self.parts + extra
        return build_group(('A',CODE,True),rows,rows+(local or []))

    def test_subtotal(self):
        subtotal = fact('3',100,'TotalOfSegmentsMember')
        self.assertEqual(self.group([subtotal])['total'],100)
        with self.assertRaises(ValueError):
            self.group([dict(subtotal,won=98)])

    def test_bridge(self):
        copy = [dict(f,table='C') for f in self.bridge]
        self.assertEqual(self.group([],self.bridge+copy)['total'],90)
        copy[1]['won'] = -11
        with self.assertRaises(ValueError):
            self.group([],self.bridge+copy)

    def test_unrelated_bridge(self):
        for changes in [dict(scale=1000),dict(code='other'),dict(won=103)]:
            rows = [dict(self.bridge[0],**changes),self.bridge[1]]
            self.assertEqual(checked_bridge(self.parts,rows,CODE,1),([],None))

    def test_signed_eliminations(self):
        rows = [fact('3',6,'One',ELIM),fact('4',4,'Two',ELIM),fact('5',-10,kind=ELIM)]
        self.assertEqual(self.group([],rows)['total'],90)
        rows[0]['won'] = 5
        with self.assertRaises(ValueError):
            self.group([],rows)

    def test_extension(self):
        rows = [fact('3',-3,'One',ELIM),fact('4',-2,kind=
            'ConsolidationAdjustmentsMemberOfMaterialReconcilingItemsMember')]
        self.assertEqual(self.group([],rows)['total'],95)

    def test_scope_and_period(self):
        facts = []
        for period,scope in [('TQQ','Consolidated'),('TQA','Separate')]:
            ctx = (f'CFY2026d{period}_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_'
                   f'ifrs-full_{scope}Member_ifrs-full_SegmentsAxis_entity1_OneMember')
            facts.append(('A','1','원',0,'N',CODE,ctx,'10'))
        self.assertEqual(source_rows(dict(st={'scope':'연결'},facts=facts)),[])

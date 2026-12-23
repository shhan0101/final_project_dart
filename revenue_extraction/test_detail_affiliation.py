"""Selected-row checks using only synthetic DART-like cells."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from detail_pilot import check_affiliation


class AffiliationTest(unittest.TestCase):
    def setUp(self):
        self.parents=[dict(name=n,adjustment=False) for n in ('가전사업부','통신사업부')]
        self.table=SimpleNamespace(grid=['','',''],unit='원',
            cells={'R1C1':'가전','R1C2':'냉장고','R1C3':'10',
                   'R2C2':'세탁기','R2C3':'20','R3C1':'통신','R3C2':'전화기','R3C3':'30'})
        self.table.meta={k:{} for k in self.table.cells}
        self.table.meta['R1C1']={'ROWSPAN':'2'}
        self.items=[dict(value=f'R{i}C3',krw=i*10) for i in range(1,4)]
        self.decide=Mock(return_value=dict(keep=['R1C3'],reason='근거 있음'))
        self.audit={}

    def check(self,title='매출',amount=60):
        return check_affiliation(self.table,dict(heading=title,table=2),self.items,
            self.parents[0],self.parents,'개요',dict(basis_scale=1,basis_amount=amount),
            self.audit,self.decide)

    def test_merged_and_other(self):
        self.assertEqual(self.check(),self.items[:2])
        self.assertEqual(self.audit['excluded'],['R3C3'])
        self.decide.assert_not_called()

    def test_selected_only(self):
        self.table.cells['R1C1']='불명'
        self.assertEqual(self.check(),self.items[:1])
        payload=self.decide.call_args.args[0]
        self.assertNotIn('candidates',payload)
        self.assertEqual(payload['items'],self.items[:2])
        self.decide.return_value=dict(keep=['R3C3'])
        with self.assertRaises(ValueError):
            self.check()

    def test_heading_requires_total(self):
        self.table.cells['R1C1']=self.table.cells['R3C1']='품목'
        self.assertEqual(self.check('사업 > 가전사업부'),self.items)
        self.decide.assert_not_called()
        self.check('사업 > 가전사업부',100)
        self.decide.assert_called_once()

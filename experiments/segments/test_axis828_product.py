import unittest
from axis828_product import CONTRACT, REV, PROD, SEG, products, dimensions, check_xml


def fact(name, amount, code=CONTRACT, member='', table='T1'):
    return dict(table=table,ctx=name,code=code,won=amount,scale=1,cell=name,
                dims={PROD:member} if member else {})


class ProductTests(unittest.TestCase):
    def setUp(self):
        self.rows=[fact('a',60,member='A'),fact('b',40,member='B'),fact('ref',100)]

    def test_underscores(self):
        for suffix in ('001','002'):
            name='udf_NOTE_'+suffix+'Member'
            self.assertEqual(dimensions('_ifrs-full_'+PROD+'_entity1_'+name),{PROD:name})

    def test_no_inferred_residual(self):
        g,=products(self.rows,115)
        self.assertTrue(g['stage1'])
        self.assertFalse(g['ok'])
        self.assertEqual(g['extra'],[])

    def test_subtotal(self):
        total=fact('t',100,member='TotalProductsAndServicesMember')
        g,=products(self.rows+[total],100)
        self.assertTrue(g['ok'])
        self.assertEqual(g['excluded'],[total])
        g,=products(self.rows+[dict(total,won=95)],100)
        self.assertFalse(g['stage1'])

    def test_wrong_scope_total_even_if_final_sum_matches(self):
        g,=products(self.rows[:2]+[fact('ref',80)],100)
        self.assertFalse(g['ok'])

    def test_bridge(self):
        rows=self.rows+[fact('r',120,REV),fact('other',20,'ifrs-full_OtherRevenue')]
        g,=products(rows,120)
        self.assertTrue(g['ok'])
        self.assertEqual(g['base'],100)
        conflicting=[fact('ref2',100,table='T2'),fact('other2',10,'ifrs-full_OtherRevenue',table='T2')]
        g,=products(rows+conflicting,120)
        self.assertFalse(g['ok'])

    def test_xml_wrong_classification(self):
        class Table:
            pre='당분기 누적 매출액'
            unit='원'
            line=1
            cells={'R1C1':'사업부문','R1C2':'당분기 매출액','R2C1':'국내','R2C2':'60','R3C1':'해외','R3C2':'40'}
            refs={(1,1):'R1C1',(1,2):'R1C2'}
            meta={}
        d=dict(st=dict(TQA=100,scope='연결'),name='테스트')
        o=dict(table='T1',unit='원',method='test',header='사업부문',rows=[
            dict(label='R2C1',value='R2C2',name='국내',krw=60),
            dict(label='R3C1',value='R3C2',name='해외',krw=40)])
        result=check_xml(d,SEG,o,{'T1':Table()})
        self.assertEqual(result['diff'],0)
        self.assertFalse(result['ok'])

import unittest
from recover_stage3 import Table, coord, money, finish, selected


class RecoverTests(unittest.TestCase):
    def setUp(self):
        self.x=dict(code='000001',company='예시',total=90000,final_table='T2')
        self.t=Table(2,'<TABLE><TR><TH>부문</TH><TH>누적</TH><TH>전분기</TH></TR>'
            '<TR><TD>가전</TD><TD>60</TD><TD>20</TD></TR>'
            '<TR><TD>전력</TD><TD>40</TD><TD>10</TD></TR>'
            '<TR><TD>연결조정</TD><TD>(10)</TD></TR>'
            '<TR><TD>합계</TD><TD>90</TD></TR></TABLE>','','','')
        self.t.unit='천원'
        self.t.grid
        self.a=dict(total='R5C2',rows=[dict(label=f'R{i}C1',value=f'T2!R{i}C2',
                     kind='adjustment' if i==4 else '사업부') for i in (2,3,4)])

    def test_consolidated(self):
        result=finish(self.x,selected(self.x,self.t,self.a),'검산')
        self.assertEqual(result['gap'],0)
        self.assertEqual(result['elimination'],-10000)
        self.assertEqual([p['weight'] for p in result['theme']],[.6,.4])

    def test_wrong_period(self):
        with self.assertRaises(ValueError):money(self.t,'R2C3')

    def test_reporting_currency(self):
        for currency in ('USD','CNY'):
            self.t.unit='천 '+currency
            ps=selected(self.x,self.t,self.a)
            with self.assertRaisesRegex(ValueError,'통화'):finish(self.x,ps,'검산')
            result=finish(dict(self.x,currency=currency),ps,'검산')
            self.assertEqual(result['gap'],0)
            self.assertEqual([v['weight'] for v in result['theme']],[.6,.4])

    def test_wrong_table(self):
        self.assertEqual(coord('T2','가전 (R2C1)',self.t.cells),'R2C1')
        for key in ('T28 R2C1','전력 (R2C1)','R999C1'):
            with self.assertRaises(ValueError):coord('T2',key,self.t.cells)

    def test_double_count(self):
        p=selected(self.x,self.t,self.a)
        with self.assertRaises(ValueError):finish(dict(self.x,total=150000),p+p[:1],'검산')

    def test_total_as_detail(self):
        self.a['rows'][0]['value']='R5C2'
        with self.assertRaises(ValueError):selected(self.x,self.t,self.a)

    def test_rounding_boundary(self):
        p=selected(self.x,self.t,self.a)
        self.assertEqual(finish(dict(self.x,total=91500),p,'검산')['gap'],-1500)
        with self.assertRaises(ValueError):finish(dict(self.x,total=91501),p,'검산')

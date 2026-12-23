import unittest
from unittest.mock import patch
from detail_pilot import expand_disclosed
from disclosed_report import integrated
from disclosed_usage import usage


class Disclosed(unittest.TestCase):
    p=dict(name='부문A',krw=100,adjustment=False,unit='원',value='R1C2',table='T1')

    def breakdown(self,other,missing=0):
        items=[dict(name=name,krw=n,unit='원',table='T2',value=f'R{i}C2')
               for i,(name,n) in enumerate([('장비',100-other-missing),('기타',other)],1)]
        return dict(parent=self.p,hits=2,children=items,status='부분' if missing else '일치',gap=missing)

    def choose(self,*seq):
        with patch('detail_pilot.expand',side_effect=seq) as fn:
            d=expand_disclosed(self.p,{},'',None,None)
            self.assertEqual(len(seq),fn.call_count)
            return d

    def test_threshold(self):
        self.assertEqual(self.choose(self.breakdown(29))['other_krw'],29)
        self.assertEqual(self.choose(self.breakdown(30),self.breakdown(5))['other_krw'],5)
        for second in (self.breakdown(60),self.breakdown(20,10),ValueError('retry failed')):
            d=self.choose(self.breakdown(30),second)
            self.assertEqual((d['status'],d['children'],d['best_other_krw']),('사업부 유지',[],30))
            self.assertTrue(d['parent_only'])
        self.assertEqual(self.choose(dict(parent=self.p,hits=0,status='미확보',children=[]))['status'],'미확보')

    def test_table_and_cells_one_call(self):
        from all_table_candidates import Table
        from unittest.mock import Mock
        parent=dict(self.p,krw=600)
        basis=dict(source=parent,external=dict(table='T3',cell='R2C2',krw=500),internal=None)
        for metric,expected,gap in [('외부매출액','net',0),('총매출액','source',100),
                                    ('매출액','source',100)]:
            raw=f'<TABLE><TR><TH>품목</TH><TH>{metric}</TH></TR><TR><TD>냉장고</TD><TD>300</TD></TR><TR><TD>세탁기</TD><TD>200</TD></TR></TABLE>'
            t=Table(2,raw,'','(단위: 원)','연결')
            t.scope='연결'
            t.unit='원'
            ask=Mock(return_value=dict(table=2,items=[dict(label=f'R{i}C1',value=f'R{i}C2') for i in (2,3)],reason='제품'))
            with patch('detail_pilot.candidates',return_value=[dict(table=2,rows=t.grid,amount_roles=[])]):
                result=expand_disclosed(parent,{2:t,3:Mock(id='T3',unit='원')},'',ask,basis)
            ask.assert_called_once()
            self.assertEqual((result['basis'],result['gap'],result['combined_other_krw']),(expected,gap,gap))
            self.assertEqual(result['parent']['krw'],600)
            self.assertIn('600',integrated(dict(parents=[parent],details=[result],total=600,gap=0)))

    def test_net_threshold(self):
        d=self.breakdown(15)
        d['children'][0]['krw']=35
        d.update(basis='net',basis_amount=50)
        self.assertTrue(self.choose(d,d)['parent_only'])
        d['children'][0]['krw']=36
        d['children'][1]['krw']=14
        self.assertEqual(self.choose(d)['combined_other_krw'],14)

    def test_partial_beats_failed_and_larger_gap(self):
        partial=self.breakdown(10,15)
        for first in (dict(status='검토',hits=1,children=[]),self.breakdown(10,20)):
            self.assertEqual(self.choose(first,partial)['gap'],15)

    def test_coordinates(self):
        from detail_pilot import normalized_ref
        from types import SimpleNamespace
        t=SimpleNamespace(id='T9',cells={'R1C1':'부문 A','R1C2':'70'})
        row=normalized_ref(t,dict(label='R1C1 부문A',value='T9!R1C2'))
        self.assertEqual((row['label'],row['value']),('R1C1','R1C2'))
        for label,value in [('R1C1 다른항목','R1C2'),('R1C1','T8!R1C2'),('R1C1','R2C9')]:
            with self.assertRaises(ValueError):
                normalized_ref(t,dict(label=label,value=value))

    def test_incomplete(self):
        d=self.choose(self.breakdown(10,5))
        html=integrated(dict(parents=[self.p],details=[d],total=100,gap=0))
        self.assertIn('기타 (계산 잔액)',html)
        self.assertIn('장비',html)
        self.assertEqual((d['status'],d['calculated_krw'],d['combined_other_krw']),('부분',5,15))
        self.assertEqual(len(self.choose(self.breakdown(10,19))['attempts']),1)
        self.assertEqual(len(self.choose(self.breakdown(10,20),self.breakdown(10))['attempts']),2)
        self.assertEqual(self.choose(self.breakdown(0,30),self.breakdown(40))['status'],'사업부 유지')

    def test_filter_residual_before_ranking(self):
        self.assertEqual(self.choose(self.breakdown(39),self.breakdown(4,34))['best_other_krw'],38)
        self.assertEqual(self.choose(self.breakdown(0,29))['status'],'부분')
        d=self.choose(self.breakdown(0,30),self.breakdown(0,31))
        self.assertEqual((d['status'],d['children'],len(d['attempts'])),('사업부 유지',[],2))
        self.assertIn('사업부 원액',integrated(dict(parents=[self.p],details=[d],total=100,gap=0)))

    def test_combined_other_before_gap_or_status(self):
        for first in (self.breakdown(55,5),self.breakdown(60)):
            best=self.choose(first,self.breakdown(0,15))
            self.assertEqual((best['status'],best['combined_other_krw']),('부분',15))
        self.assertEqual(self.choose(self.breakdown(0,30),self.breakdown(30))['status'],'사업부 유지')

    def test_tie_prefers_specific_distinct_labels(self):
        from detail_pilot import select_detail
        broad=self.breakdown(29)
        broad['children'][0]['name']='제품매출'
        specific=self.breakdown(29)
        self.assertEqual(select_detail([broad,specific])['children'],specific['children'])
        split=self.breakdown(29)
        split['children'][0]['krw']=51
        split['children'].append(dict(split['children'][0],krw=20,value='R3C2'))
        self.assertEqual(select_detail([specific,split])['children'],specific['children'])
        split['children'][-1]['name']='부품'
        self.assertEqual(select_detail([specific,split])['children'],split['children'])

    def test_usage(self):
        u=dict(input_tokens=100,output_tokens=10,total_tokens=110,
               input_tokens_details=dict(cache_write_tokens=60,cached_tokens=20))
        self.assertEqual(usage(u)['cost'],14700)

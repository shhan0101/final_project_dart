"""Synthetic cells only. A change of stage must not change the rounding budget."""
import unittest
from unittest.mock import Mock

from choose_filing_table import eligible
from detail_limits import parts_limit, total_scale
from detail_pilot import Table, parent_rows
from disclosed_report import integrated
from integration_check import check_recovered, integrate
from product_recovery import checked_options, select_cells
from revenue_route import part, verify
from segment_basis import basis_search
from stage3 import code_bridge


class CellRounding(unittest.TestCase):
    def test_grouped_xbrl_survives_integration_and_recovery(self):
        refs = [dict(table='T1',cell=f'R{i}C2',scale=10**6,unit='백만원',
                     amount=30_000_000,sign=1) for i in (2,3)]
        parts = [part('장비',refs)]
        x = dict(code='000000',company='시험',parents=parts,precision=1)
        data = dict(rows={},parents={'S1':dict(name='장비',source=60_000_000)},bridge=None)
        for gap in (800_000,1_000_000,-1_000_000,1_000_001,-1_000_001):
            x['total']=60_000_000-gap
            for check in (lambda: verify(parts,x['total'],1),
                          lambda: integrate(x,data,[])['gap'],
                          lambda: check_recovered(x,parts)['gap']):
                with self.subTest(gap=gap):
                    if abs(gap)<=1_000_000:
                        self.assertEqual(check(),gap)
                    else:
                        with self.assertRaises(ValueError):
                            check()

    def test_plain_cells_and_product_candidates_use_statement_unit(self):
        raw=('<TABLE><TR><TH>구분</TH><TH>누적 매출액</TH></TR>'
             '<TR><TD>장비</TD><TD>70</TD></TR><TR><TD>부품</TD><TD>50</TD></TR></TABLE>')
        t=Table(1,raw,'','(단위: 천원)','')
        t.grid
        ask=Mock(return_value=dict(items=[dict(segment='',label=f'R{i}C1',
                 value=f'R{i}C2',adjustment=False) for i in (2,3)]))
        row=dict(raw=raw,final_raw=raw,final_table='T1',company='시험',scope='연결',
                 code='000000',level='PRODUCT',precision=1)
        for gap in (1000,1001):
            row['total']=120000-gap
            opt=dict(table='T1',unit='천원',gap=gap,gap_won=gap,
                     rows=[dict(cell='R2C2',won=70000),dict(cell='R3C2',won=50000)])
            self.assertEqual(eligible(opt,row['total'],1),gap==1000)
            self.assertEqual(bool(checked_options([opt],row['total'],1)),gap==1000)
            for check in (lambda: parent_rows(row,t,ask)[0],lambda: select_cells(row,t,'',ask)[1]):
                if gap==1000:
                    self.assertEqual(check_recovered(row,check())['gap'],gap)
                else:
                    with self.assertRaises(ValueError):
                        check()

    def test_external_ledger_counts_only_external_cells(self):
        raw=('<TABLE><TR><TH>구분</TH><TH>장비</TH><TH>부품</TH></TR>'
             '<TR><TD>외부매출</TD><TD>80000</TD><TD>169500</TD></TR></TABLE>')
        t=Table(1,raw,'','2026년 3분기 (단위: 원)','')
        t.scope='연결'
        ps=[dict(table='T2',name=name,krw=amount,adjustment=i==3,unit='천원',value=f'R{i}C2')
            for i,(name,amount) in enumerate([('장비',100000),('부품',200000),('조정',-50000)],1)]
        x=dict(code='000000',company='시험',parents=ps,total=250000,precision=1000)
        parents={'S1':ps[0],'S2':ps[1]}
        x['basis']=basis_search(ps,{1:t},x['total'],x['precision'])
        bridge=code_bridge(x,{1:t},parents)
        self.assertIsNotNone(bridge)
        data=dict(rows={},bridge=bridge,parents={k:dict(name=p['name'],source=p['krw'])
                                                for k,p in parents.items()})
        result=integrate(x,data,[])
        self.assertEqual((result['gap'],result['elimination']),(-500,0))
        with self.assertRaisesRegex(ValueError,'group total'):
            integrate(dict(x,total=250002),data,[])
        self.assertEqual(basis_search(ps,{1:t},250002,1000)['status'],'unresolved')

    def test_mixed_scales_and_legacy_precision(self):
        self.assertEqual(total_scale({}),1)
        self.assertEqual(total_scale(dict(total_source=dict(scale=1000))),1000)
        parts=[dict(unit='원',sources=[dict(scale=1),dict(scale=1000)]),
               dict(unit='백만원',adjustment=True)]
        self.assertEqual(parts_limit(1,parts),500501)

    def test_grouped_parent_detail_and_report(self):
        parent=dict(name='가전',krw=60_000_000,table='T1',value='R2C2',
                    unit='백만원',adjustment=False,sources=[dict(scale=10**6),dict(scale=10**6)])
        child=dict(name='냉장고',krw=59_200_000,unit='원',table='T2',value='R2C2')
        detail=dict(parent=parent,children=[child],status='일치')
        x=dict(code='000000',company='시험',parents=[parent],details=[detail],total=60_000_000,gap=0)
        self.assertIn('냉장고',integrated(x))
        data=dict(parents={'S1':dict(name='가전',source=parent['krw'])},bridge=None,
                  tables={'T2':dict(unit='원')},rows={'T2:R2C2':dict(krw=child['krw'],
                  prior=[('S1','detail')],owner='',label=child['name'])})
        decisions=[dict(ref='T2:R2C2',segment='S1',basis='source',role='main',why='test')]
        self.assertEqual(integrate(x,data,decisions)['groups'][0]['parts'],['T2:R2C2'])

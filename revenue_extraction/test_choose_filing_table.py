import unittest
from all_table_candidates import table_unit
from choose_filing_table import run, payload,eligible

class TestSelection(unittest.TestCase):
    def test_keep_choice_within_rounding_tolerance(self):
        def option(unit,values):
            rows=[dict(name=n,cell=k,won=w,adj=False) for n,k,w in zip(['철강','섬유'],['C1','C2'],values)]
            return dict(rows=rows,gap=sum(values)-10020,table='T1',unit=unit,method='상위 부문',
                        concept='사업부',kind='사업부 단서',status='표시단위 이내',source='XML')
        lookup={1:option('천원',[6000,4000]),2:option('원',[6020,4000]),3:option('원',[7000,3020])}
        p=dict(total_won=10020,options=[dict(number=n) for n in lookup],tables={'T1':{'grid':''}})
        b=run(p,lookup,lambda _:1)
        self.assertIs(b['selected'],lookup[1])
        self.assertIsNone(run(p,lookup,lambda _:0)['selected'])
        self.assertIs(run(p,lookup,lambda _:2)['selected'],lookup[2])
        lookup[2]['rows'][0]['name']='전자'
        self.assertEqual(run(p,lookup,lambda _:1)['number'],1)
        self.assertFalse(eligible(option('원',[6023,4000]),10020))
        self.assertFalse(eligible(option('천원',[6000,4000]),0))
        bad=option('원',[6020,4000])
        bad['rows'][1]['cell']='C1'
        self.assertFalse(eligible(bad,10020))

    def test_no_quarter_only_fallback(self):
        r=dict(statement={'scope':'연결','FQA':10000},code='test',receipt='1',name='회사',candidates=[{}])
        p=payload(r,'')
        self.assertIsNone(p['total_won'])
        self.assertIsNone(p['period'])
        self.assertEqual(p['options'],[])

    def test_long_header_unit(self):
        self.assertEqual(table_unit('<TABLE>'+' '*900+'<THEAD><TR><TH>단위 : 천원</TH></TR></THEAD>','단위 : 백만원'),'천원')

    def test_select(self):
        s='<TITLE>1. 사업의 개요</TITLE><P>연결회사 제조업</P><TITLE>4. 영업부문</TITLE><P>부문별 매출입니다</P><TABLE WIDTH="1"><TR><TD>전자</TD><TD>6000</TD></TR></TABLE>'
        rows=[dict(name=n,cell=k,won=w,adj=False,member='') for n,k,w in [('전자','R1C2',6000),('화학','R2C2',4000)]]
        g=dict(rows=rows,gap=0,table='T1',axis='',source='XML',unit='원',concept='사업부',kind='사업부 단서',method='상위 부문',status='표시단위 이내',fixed=[],basis='')
        r=dict(statement={'scope':'연결','TQA':10000},code='test',receipt='1',name='회사',candidates=[g,g])
        lookup={}
        p=payload(r,s,lookup)
        self.assertEqual(len(p['options']),1)
        self.assertIn('제조업',p['overview'])
        self.assertEqual(p['options'][0]['number'],1)
        self.assertIs(run(p,lookup,lambda _:1)['selected'],g)
        reviewed=run(p,lookup,lambda _:0,reviewer=lambda _:1)
        self.assertIs(reviewed['selected'],g)
        self.assertEqual(reviewed['source'],'review')
        self.assertEqual(reviewed['model_number'],0)
        for bad in (2,-1,True,None,1.0,'1',{'number':1,'amount':10000}):
            self.assertIsNone(run(p,lookup,lambda _:bad)['selected'])
        self.assertIsNone(run(dict(p,options=[]),{},lambda _:self.fail())['selected'])
        with self.assertRaises(ValueError):
            run(dict(p,options=[]),lookup,lambda _:self.fail())
        def tamper(packet):
            packet['options'][0]['rows'][0]['won']=1
            return 1
        self.assertEqual(run(p,lookup,tamper)['selected']['rows'][0]['won'],6000)
        g2=dict(g,rows=[dict(x,name=x['name']+'제품') for x in rows])
        lookup={}
        p=payload(dict(r,candidates=[g,g2]),s,lookup)
        self.assertEqual(len(p['tables']),1)
        self.assertIs(run(p,lookup,lambda _:2)['selected'],g2)
        self.assertEqual(run(p,lookup,lambda _:0,reviewer=lambda _:2)['number'],2)
        self.assertIsNone(run(p,lookup,lambda _:0,reviewer=lambda _:0)['selected'])

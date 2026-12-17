import unittest
from choose_filing_table import run

def table(rows):
    return '<P>당분기 매출액 (단위: 원)</P><TABLE WIDTH="400">'+''.join(
        '<TR><TD>'+label+'</TD><TD>'+amount+'</TD></TR>' for label,amount in rows)+'</TABLE>'

XML=table([('구분','당분기 누적 매출액'),('광학','600'),('금속','400'),('합계','1000')])
BRIDGE=table([('구분','누적 매출액'),('계속영업 소계','900'),('중단영업','100'),('총 수익','1000')])
PROOF=dict(table='T2',continuing='R2C2',discontinued='R3C2',total='R4C2')
PAIRS=[['R2C1','R2C2'],['R3C1','R3C2']]

class TestExplore(unittest.TestCase):
    def route(self,total=1000,xml=XML,proof=None,rows=PAIRS,opened=('T1',),first=0,second=0,extra=None):
        self.calls=[]
        p=dict(company='예시',code='sample',receipt='1',scope='연결',period='CFY2026dTQA',
               total_won=total,overview='제조업',options=[dict(number=1)])
        lookup={1:dict(rows=[dict(cell='a',won=500),dict(cell='b',won=total-500)],gap=0,unit='원')}
        def review(packet):
            self.calls.append('review')
            self.assertNotIn('trace',packet)
            return second
        def agent(prompt,request):
            if 'index' in request:
                self.calls.append('index')
                return dict(open=list(opened))
            self.calls.append('read')
            return dict(table='T1',rows=rows,bridge=proof,**(extra or {}))
        return run(p,lookup,lambda _:first,reviewer=review,search=agent,xml=xml)

    def test_fast_paths(self):
        self.assertEqual(self.route(first=1)['source'],'primary')
        self.assertEqual(self.calls,[])
        self.assertEqual(self.route(second=1)['source'],'review')
        self.assertEqual(self.calls,['review'])
        self.assertIsNone(self.route(second=2)['selected'])
        self.assertEqual(self.calls,['review'])

    def test_two_zeroes(self):
        r=self.route()
        self.assertEqual(self.calls,['review','index','read'])
        self.assertEqual(r['source'],'explore')
        self.assertEqual([x['won'] for x in r['selected']['rows']],[600,400])

    def test_adjustment(self):
        r=self.route(900,XML+BRIDGE,PROOF,opened=('T1','T2'))
        self.assertEqual(r['selected']['rows'][-1]['won'],-100)
        self.assertEqual(r['selected']['gap'],0)
        for proof in (None,dict(PROOF,discontinued='R2C2')):
            self.assertIsNone(self.route(900,XML+BRIDGE,proof,opened=('T1','T2'))['selected'])
        self.assertIsNone(self.route(900,XML+BRIDGE,PROOF)['selected'])

    def test_reject_invalid_evidence(self):
        for kw in [dict(rows=PAIRS[:1]*2),dict(opened=('T99',)),dict(opened=()),
                   dict(extra={'amount':1000}),dict(rows=[['R2C1','R3C2'],['R3C1','R2C2']]),
                   dict(xml=XML.replace('광학','제품매출').replace('금속','상품매출')),
                   dict(xml=XML.replace('당분기 누적','전분기 3개월')),dict(total=700)]:
            with self.subTest(kw=kw):
                r=self.route(**kw)
                self.assertIsNone(r['selected'])
                self.assertEqual(r['unallocated_won'],kw.get('total',1000))

import unittest
from review_basis import workflow, SEG, PROD, Table, Grid, detail_breakdowns, same_components


def fact(k,name,amount,parent=''):
    path=[('T2:R1C1',parent)] if parent else []
    key='T2:R2C'+str(k)
    return dict(ref='T2:R3C'+str(k),won=amount,scale=1,name=name,label=key,
                paths=[path+[(key,name)]],role='part')


def group(key,axis,parts):
    return dict(id=key,axis=axis,parts=parts,others=[],source='XML',exact=True,
                mixed=False,basis='공시 기준',concept='')


class BasisTests(unittest.TestCase):
    def setUp(self):
        self.a=group('A',SEG,[fact(1,'식품',60),fact(2,'의류',40)])
        self.b=group('B',PROD,[fact(3,'과자',40,'식품'),fact(4,'우유',20,'식품'),fact(5,'옷',40)])
        self.state=dict(c='test',receipt='1',company='example',statement=dict(TQA=100,scope='연결'),
                        candidates=[self.a,self.b])

    def test_parent_and_product(self):
        result=workflow().invoke(self.state)
        self.assertEqual(result['selected'],'A')
        self.assertEqual([r['won'] for r in result['verified_details'][0]],[40,20])
        self.assertEqual(result['held'],['T2:R3C5'])

    def test_shared(self):
        self.b['parts'][0]['ref']=self.a['parts'][0]['ref']
        result=workflow().invoke(self.state)
        self.assertFalse(result['verified_details'])
        self.assertIn('동일 셀 설명',[l['kind'] for l in result['links']])

    def test_no_parent_hint(self):
        for f in self.b['parts']:
            f['paths']=[[(f['label'],f['name'])]]
        result=workflow().invoke(self.state)
        self.assertFalse(result['verified_details'])
        self.assertFalse(result['links'])

    def test_conflicting_basis(self):
        self.b['basis']='조정 전'
        self.assertFalse(workflow().invoke(self.state)['verified_details'])

    def test_cited_selection(self):
        self.b['axis']=SEG
        self.assertFalse(workflow().invoke(self.state)['selected'])
        answer=dict(id='A',ref='T2:R2C1',quote='식품')
        self.assertEqual(workflow(lambda *_:answer).invoke(self.state)['selected'],'A')
        for change in [dict(id='Z'),dict(quote='가짜'),dict(won=60)]:
            self.assertFalse(workflow(lambda *_:answer|change).invoke(self.state)['selected'])

    def test_model_link_is_not_money(self):
        f=self.b['parts'][-1]
        f['paths'][0].append(('T2:R1C9','의류 부문 취급'))
        link=dict(parent=1,ref=f['ref'],source='T2:R1C9',quote='의류')
        state=workflow(lambda *_:dict(links=[link])).invoke(self.state)
        self.assertTrue(any(l['kind']=='인용 관계' for l in state['links']))
        self.assertNotIn(1,state['verified_details'])
        state=workflow(lambda *_:dict(links=[dict(link,won=40)])).invoke(self.state)
        self.assertFalse(any(l['kind']=='인용 관계' for l in state['links']))

    def test_product_only(self):
        self.state['candidates']=[self.b]
        result=workflow(load_details=lambda _:self.fail('사업부 없이 세부 탐색')).invoke(self.state)
        self.assertFalse(result['selected'])
        self.assertNotIn('ctx',result)

    def test_untagged_detail_requires_subtotal_and_company_total(self):
        def scan(subtotal,total):
            raw=f"""<TABLE ><TR><TH>사업부문</TH><TH>품목</TH><TH>매출액</TH></TR>
            <TR><TD ROWSPAN="3">식품부문</TD><TD>사과</TD><TD>40</TD></TR>
            <TR><TD>배</TD><TD>20</TD></TR>
            <TR><TD>식품 계</TD><TD>{subtotal}</TD></TR>
            <TR><TD>의류</TD><TD>옷</TD><TD>40</TD></TR>
            <TR><TD COLSPAN="2">합계</TD><TD>{total}</TD></TR></TABLE>"""
            grid=Grid(Table(7,raw,'','단위:원',''))
            return list(detail_breakdowns(grid,dict(total=100,parents=[dict(name='식품')])))
        self.assertEqual(len(scan(60,100)),1)
        self.assertEqual(scan(80,100),[])
        self.assertEqual(scan(60,120),[])

    def test_two_sources_cannot_match_by_total_only(self):
        b=group('B',SEG,[fact(3,'식품부문',60),fact(4,'의류',40)])
        self.assertTrue(same_components(self.a,b))
        b['parts'][0]['won']=40
        b['parts'][1]['won']=60
        self.assertFalse(same_components(self.a,b))

    def test_two_stages(self):
        self.state.update(candidates=[self.a],rejected=[])
        def details(state):
            self.assertEqual(state['ctx']['axis'],SEG)
            return dict(candidates=[self.b],rejected=[])
        result=workflow(load_details=details).invoke(self.state)
        self.assertIn(0,result['verified_details'])

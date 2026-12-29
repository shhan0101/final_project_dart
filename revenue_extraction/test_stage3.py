import unittest
from unittest.mock import patch
from integration_check import integrate
from stage3 import eligible,code_bridge,detail_decisions
from composition import weights


class TableSelection(unittest.TestCase):
    def setUp(self):
        self.data=dict(company='시험',parents={'S1':dict(name='가전',source=100)},
                       tables={},rows={},bridge=None)
        self.x=dict(code='000001',company='시험',total=100,
                    parents=[dict(unit='원',adjustment=False,table='T0',value='R1C1')])

    def add(self,tid,role,amounts=(60,20,20),owner='법인A',sid='S1'):
        self.data['tables'][tid]=dict(unit='원')
        for i,n in enumerate(amounts):
            self.data['rows'][f'{tid}:R{i+1}C2']=dict(label=['냉장고','세탁기','기타'][i],
                krw=n,owner=owner,prior=[[sid,role]])

    def compose(self,decisions):
        r=integrate(self.x,self.data,decisions)
        return weights(r,decisions)['groups'][0]

    def test_net_detail_keeps_verified_denominator(self):
        self.add('T1','detail',amounts=(50,30),owner='')
        for v in self.data['rows'].values():
            v['detail_basis']='net'
        self.data['bridge']=dict(rows=[dict(id='S1',external=80,gross=100,signed_internal=-20,unit_won=1)])
        self.x['total']=80
        decisions=detail_decisions(self.data)
        g=self.compose(decisions)
        self.assertEqual((g['basis'],g['denominator']),('net',80))
        self.assertEqual(g['parts'][0]['within'],50/80)

    def test_residual_below_threshold(self):
        self.add('T1','detail',amounts=(51,20),owner='')
        parts=self.compose(detail_decisions(self.data))['parts']
        self.assertEqual(parts[-1]['computed_amount'],29)
        self.assertIsNone(parts[-1]['amount'])

    def test_residual_at_threshold(self):
        self.add('T1','detail',amounts=(50,20),owner='')
        parts=self.compose(detail_decisions(self.data))['parts']
        self.assertEqual(parts[0]['label'],'사업부 유지')
        self.assertNotIn('computed_amount',parts[0])

    def test_verified_rows_stay_together(self):
        self.add('T1','detail',owner='')
        self.add('T2','main')
        self.add('T3','alternate')
        decisions=detail_decisions(self.data)
        g=self.compose(decisions)
        self.assertEqual(g['basis'],'source')
        self.assertEqual([v['amount'] for v in g['parts']],[60,20,20])
        self.assertEqual(g['parts'][-1]['kind'],'other')

    def test_archived_affiliates_cannot_replace_missing_detail(self):
        self.add('T1','main')
        self.add('T2','alternate')
        decisions=detail_decisions(self.data)
        self.assertTrue(all(d['role']=='exclude' for d in decisions))
        g=self.compose(decisions)
        self.assertEqual((g['basis'],g['parts'][0]['label']),('none','사업부 유지'))

    def test_duplicate_assignment(self):
        self.add('T1','detail',owner='')
        self.data['rows']['T1:R1C2']['prior'].append(['S2','detail'])
        with self.assertRaises(ValueError):
            detail_decisions(self.data)


class Integration(unittest.TestCase):
    def matrix_case(self,with_internal):
        from detail_pilot import Table
        from segment_basis import basis_search
        names=['장비','부품']
        raw='<TABLE><TR><TH>부문</TH><TH>장비</TH><TH>부품</TH></TR>'
        if with_internal:
            raw+='<TR><TD>내부매출</TD><TD>20</TD><TD>30</TD></TR>'
        raw+='<TR><TD>외부매출</TD><TD>80</TD><TD>170</TD></TR></TABLE>'
        t=Table(1,raw,'','2026년 3분기 (단위: 원)','')
        t.scope='연결'
        t.grid
        ps=[dict(name=n,table='T2',value=f'R2C{i}',krw=100*i,adjustment=False,unit='원')
            for i,n in enumerate(names,1)]
        state=basis_search(ps,{1:t},250)
        x=dict(code='000000',company='테스트',parents=ps,total=250,basis=state)
        return x,{1:t},{'S1':ps[0],'S2':ps[1]}

    def test_code_net_without_model(self):
        for internal in (True,False):
            x,tabs,ps=self.matrix_case(internal)
            bridge=code_bridge(x,tabs,ps)
            self.assertEqual(bridge['rows'][0]['signed_internal'],-20 if internal else None)
            res=integrate(x,dict(rows={},bridge=bridge,parents={k:dict(name=p['name'],source=p['krw'])
                                    for k,p in ps.items()}),[])
            self.assertEqual(res['elimination'],0)
            self.assertEqual([g['weight'] for g in weights(res,[])['groups']],[.32,.68])

    def test_bad_code_net(self):
        x,tabs,ps=self.matrix_case(False)
        x['basis']['segments']['R2C1']['external']['krw']+=1
        with self.assertRaises(ValueError):code_bridge(x,tabs,ps)
        x['basis']['status']='conflict'
        self.assertIsNone(code_bridge(x,tabs,ps))
    def setUp(self):
        self.x=dict(code='000000',company='시험',level='SEGMENT',scope='연결',checked=True,
                    parents=[dict(adjustment=False,unit='원'),dict(adjustment=True,krw=-20,unit='원')],
                    total=80,basis=dict(status='verified'))
        self.data=dict(parents=dict(S1=dict(name='부문',source=100)),
                       bridge=dict(rows=[dict(id='S1',external=80,gross=100,signed_internal=-20,unit_won=1)]),
                       rows={},tables=dict(T1=dict(unit='원')))
        self.decisions=[]

    def add(self,n,basis,role='detail'):
        ref=f'T1:R{len(self.decisions)+1}C1'
        self.data['rows'][ref]=dict(krw=n,prior=[('S1',role)],owner='',label='품목')
        self.decisions.append(dict(ref=ref,segment='S1',basis=basis,role='main',why='test'))

    def result(self):
        return integrate(self.x,self.data,self.decisions)

    def test_routing(self):
        self.assertTrue(eligible(self.x))
        self.assertTrue(eligible(dict(self.x,basis={})))
        self.assertFalse(eligible(dict(self.x,level='PRODUCT')))
        self.assertTrue(eligible(dict(self.x,basis={},affiliate=dict(rows=[1]))))

    def test_foreign_currency(self):
        self.add(80,'net')
        for currency in ('USD','CNY'):
            self.x['currency']=self.data['currency']=currency
            for p in self.x['parents']:p['unit']=currency
            self.data['tables']['T1']['unit']=currency
            self.assertTrue(eligible(self.x))
            result=self.result()
            self.assertEqual((result['currency'],result['gap']),(currency,0))
            self.data['tables']['T1']['unit']='원'
            with self.assertRaisesRegex(ValueError,'통화'):self.result()
        self.assertFalse(eligible(dict(self.x,currency='UNKNOWN')))

    def test_gross_once(self):
        self.add(100,'gross')
        r=self.result()
        self.assertEqual((r['total'],r['elimination'],r['groups'][0]['adjustment']),(80,0,-20))

    def test_net_no_second_deduction(self):
        self.add(80,'net')
        r=self.result()
        self.assertEqual(r['groups'][0]['adjustment'],0)
        self.assertEqual(len(r['groups'][0]['parts']),1)

    def test_wrong_scope(self):
        self.add(80,'net','main')
        self.assertFalse(self.result()['groups'][0]['parts'])

    def test_mixed_and_duplicate(self):
        self.add(50,'gross')
        self.add(30,'net')
        self.assertFalse(self.result()['groups'][0]['parts'])
        self.decisions[1]['ref']=self.decisions[0]['ref']
        with self.assertRaises(ValueError):self.result()

    def test_unbalanced(self):
        self.add(40,'net')
        self.assertFalse(self.result()['groups'][0]['parts'])
        self.x['total']=82
        with self.assertRaises(ValueError):self.result()

    def composition(self):
        for row in self.decisions:
            row['kind']='specific'
        return weights(self.result(),self.decisions)['groups'][0]

    def test_proxy_and_gap(self):
        self.add(71,'subsidiary','main')
        self.data['rows']['T1:R1C1']['owner']='사업자'
        g=self.composition()
        self.assertEqual((g['basis'],g['parent'],g['parts'][0]['label']),('none',80,'사업부 유지'))

    def test_parent_only_blocks_new_affiliate_split(self):
        self.x['parents'][0].update(table='T2',value='R1C2')
        self.x['details']=[dict(parent=self.x['parents'][0],parent_only=True)]
        self.add(100,'subsidiary','main')
        self.data['rows']['T1:R1C1']['owner']='사업자'
        g=self.composition()
        self.assertEqual((g['basis'],g['parent'],g['parts'][0]['label']),('none',80,'사업부 유지'))

    def test_residual_limit_including_proxy(self):
        for basis,role,amount in [('source','detail',70),('subsidiary','main',70),('net','detail',56)]:
            self.setUp()
            self.add(amount,basis,role)
            if role=='main':
                self.data['rows']['T1:R1C1']['owner']='사업자'
            g=self.composition()
            self.assertEqual(g['basis'],'none')
            self.assertEqual(g['parts'][0]['label'],'사업부 유지')

    def test_rounding_changes_only_denominator(self):
        for n in (79,81):
            self.setUp()
            self.add(n,'net')
            g=self.composition()
            self.assertEqual((g['parent'],g['denominator'],len(g['parts'])),(80,n,1))
            self.assertEqual((g['parts'][0]['amount'],g['parts'][0]['within']),(n,1))

    def test_normalized_and_overflow(self):
        self.data['bridge']=None
        self.add(80,'source')
        self.assertEqual(self.composition()['parts'][0]['within'],0.8)
        self.add(30,'source')
        self.assertEqual(self.composition()['basis'],'none')

    def test_affiliate_overlap(self):
        self.add(60,'subsidiary','overlap')
        self.data['rows']['T1:R1C1']['owner']='사업자'
        self.assertEqual(self.composition()['basis'],'none')

import unittest
from ratio50_v5 import build,verify,route,END
from table_search50 import Table

class Branches(unittest.TestCase):
    def fixture(self,amount=100):
        t=Table(1,'<TR><TD>A</TD><TD>60</TD></TR><TR><TD>B</TD><TD>35</TD></TR>','','단위 : 원','')
        n=dict(name='부문',table='T2',refs=['T2:R1C2'],net=amount,gross=95,won=amount,basis='외부 검산')
        g=dict(id=0,table='T1',basis='외부 net',scope='full',parts=[['A','R1C2'],['B','R2C2']])
        return dict(tree=[n],tables={'T1':t},pending=[0],passed={},history=[],remaining=[('T2',0,1)],goal=0,
            current=dict(answer=dict(groups=[g]),pages=[('T1',0,2)]))
    def test_exact_five_percent_retries_without_switching_to_gross(self):
        s=self.fixture()
        s.update(verify(s))
        self.assertEqual(s['history'][0]['checks'][0]['status'],'오차 5% 이상')
        self.assertEqual(route(s),'search')
        s.update(verify(s));s.update(verify(s))
        self.assertEqual(route(s),END)
    def test_below_five_percent_stops(self):
        s=self.fixture(99);s.update(verify(s))
        self.assertEqual(route(s),END)
        self.assertEqual(s['passed'][0]['status'],'5% 미만')
    def test_pass_stops(self):
        s=self.fixture(95);s.update(verify(s))
        self.assertEqual(route(s),END)
        self.assertEqual(s['passed'][0]['error'],'0.00000%')
    def test_shared_cell(self):
        s=self.fixture(95)
        gs=s['current']['answer']['groups']
        gs.append(dict(gs[0],id=1))
        s['tree']*=2;s['pending'].append(1)
        s.update(verify(s))
        self.assertEqual(s['pending'],[0,1])
    def test_exhausted(self):
        s=self.fixture();s['remaining']=[];s.update(verify(s))
        self.assertEqual(route(s),END)
    def test_partial_pass_and_unseen_pages(self):
        calls=[]
        def stub(c,r,p):
            calls.append(p)
            if r:return {}
            return dict(groups=[dict(id=0,table='T17',basis='raw',scope='full',parts=[['제품','R3C5'],['상품','R4C5']])])
        s=build(stub).invoke(dict(code='344820'))
        self.assertEqual(len(calls),3)
        self.assertEqual([x['id'] for x in calls[1]['parents']],[1,2])
        self.assertEqual(len(calls[1]['previous']),2)
        pages=[p for h in s['history'] for p in h['pages']]
        self.assertEqual(len(pages),len(set(pages)))


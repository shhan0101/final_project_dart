import unittest
from ratio50_v4 import build,index,normalize,parents,schedule,Table,pages
class TestTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=build().invoke(dict(code='000720',live=False))
    def test_parent(self):
        n=self.s['tree'][0]
        self.assertEqual((n['name'],n['won'],n['axis']),('토목',2098584000000,'지역'))
        self.assertEqual([x['won'] for x in n['children']],[1101441000000,997143000000])
        self.assertEqual(len(self.s['tree']),3)
        self.assertTrue(any('독립 검산 제외' in x['status'] for x in self.s['checks']))
    def test_same_name_insufficient(self):
        rows=parents('000720')[:2]
        t=self.s['tables']['T6']
        fresh=Table(6,t.raw,'',t.pre,t.post)
        _=fresh.grid
        fresh.meta['R3C1'].pop('ROWSPAN')
        self.assertEqual(len(normalize(rows,{'T6':fresh})),2)
        self.assertEqual(len(normalize(rows[:1],{'T6':t})[0]['children']),0)
    def test_no_feedback(self):
        s=self.s
        changed=dict(s,tree=[dict(n,won=1) for n in s['tree']],checks=[dict(status='오차 초과')])
        self.assertEqual(schedule(changed)['plan'],s['plan'])
        keys={k for batch in s['plan'] for k,a,b in batch}
        self.assertGreater(len(keys),9)
        self.assertEqual(len(keys)+len(s['skipped']),len(s['tables']))
    def test_page_coverage(self):
        t=self.s['tables']['T6']
        self.assertEqual([i for _,a,b in pages(t,50) for i in range(a,b)],list(range(len(t.grid))))

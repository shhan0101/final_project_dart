import unittest
from tf50_graph import build,require_receipt,needs_search,codes,parents,base,read
from tf50_split import routing_items

class TestRouting(unittest.TestCase):
    def simulate(self,raw,reviewed,answer):
        def items(labels):
            return [dict(id=i,tags=t,why='') for i,t in enumerate(labels)]
        entries=routing_items(items(raw),items(reviewed))
        def start(s):
            return dict(items=entries,todo=[e for e in entries if needs_search(e)])
        calls=[]
        def agent(c,todo):
            calls.append([x['id'] for x in todo])
            return dict(items=[dict(id=i) for i in answer])
        res=build(start,agent).invoke(dict(code='demo'))
        return calls,res['receipt']['searched']
    def test_initial_or_reviewed(self):
        self.assertEqual(self.simulate([[29,30],[1],[1]],[[29],[1,2],[1]],[1,0]),([[0,1]],[0,1]))
    def test_single_duplicate(self):
        self.assertEqual(self.simulate([[1,1]],[[1,1]],[]),([],[]))
    def test_missing_or_duplicate_response(self):
        for ans in [[],[0,0],[1]]:
            with self.assertRaises(ValueError):self.simulate([[1,2]],[[1,2]],ans)
    def test_unclassified(self):
        self.assertEqual(self.simulate([[0]],[[0]],[0]),([[0]],[0]))
    def test_frozen_run(self):
        count=0
        for c in codes:
            if not parents(c):continue
            items=require_receipt(c)
            raw=read(base/(c+'_1.json'))['items']
            ids=read(base/(c+'_route.json'))['searched']
            self.assertTrue(all(x['id'] in ids for x in raw if len(set(x['tags']))>1))
            count+=len(items)
        self.assertEqual(count,121)

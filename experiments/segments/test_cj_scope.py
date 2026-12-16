import unittest
from types import SimpleNamespace as Obj
from cj_scope import reconcile,check_basis
class Rules(unittest.TestCase):
    def test_cj(self):
        children=[Obj(p=i,name=n) for i,n in enumerate(['식품','바이오','기타'])]
        parents={i:[x.name,10,20] for i,x in enumerate(children)}
        def fact(k,label):
            return dict(label=label,table='T20',net=None,gross=None,raw=5,refs=[k])
        facts={s:fact(s,n) for s,n in [('a','상품'),('b','기 타'),('c','혼합'),('d','전체')]}
        pick=lambda ref,i:Obj(ref=ref,ids=[i],mode='use',why='')
        res=reconcile(children,facts,[pick('a',0),pick('a',0),pick('c',0),pick('c',1),pick('d',2)],parents)
        self.assertEqual(len(res['checks']),2)
        self.assertEqual(len(res['items']),3)
        self.assertEqual(res['checks'][0]['unknown_refs'],['a','b'])
        self.assertEqual(res['checks'][0]['blocked'],['c'])
        self.assertEqual(res['items'][-1]['tags'],['기타'])
        self.assertIsNone(res['checks'][0]['net']['delta'])
    def test_mixed_scope_and_basis(self):
        g=[dict(net=10,gross=None,scope='CJ그룹')]
        def check(k):return check_basis(g,k,10,[],[])
        self.assertTrue(check('net')['match'])
        self.assertFalse(check('gross')['match'])
        g[0]['scope']='하위회사'
        self.assertFalse(check('net')['match'])
        self.assertEqual(check('net')['unresolved'],10)
        self.assertIsNone(check('net')['delta'])
        g[0].update(scope='CJ그룹',net=8)
        self.assertEqual(check('net')['delta'],-2)
        self.assertEqual(check('net')['unresolved'],2)
        self.assertIsNone(check_basis(g,'net',10,[1],[])['delta'])
if __name__=='__main__':unittest.main()

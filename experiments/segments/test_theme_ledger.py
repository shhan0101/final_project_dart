import tempfile
import unittest
from pathlib import Path
from theme_ledger import check, ledger, freeze, read_frozen, representative
from compare50 import judge, evaluate


class TestSealed(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(check(95,100,5)['status'],'검토')
        self.assertEqual(check(104,100,5)['status'],'통과')
        self.assertEqual(check(105,100,5)['status'],'검토')
        self.assertEqual(check(0,0,5)['status'],'비교 불가')
        self.assertEqual(judge(9900,10000)[0],'검토')
        self.assertEqual(judge(10099,10000)[0],'PASS')

    def test_ledger(self):
        p=[dict(id=0,name='부문',won=100)]
        rr=[dict(parent=0,won=v,ref=str(v),method='재탐색 분리') for v in [60,20]]
        a=ledger(p,rr,[],100)
        self.assertEqual(a['company']['gap'],-20)
        self.assertEqual(a['parents'][0]['status'],'검토')
        self.assertEqual(a['company']['status'],'검토')
        self.assertEqual(a['adjustment'],0)
        with self.assertRaises(ValueError):ledger(p,rr+rr,[],100)

    def test_subs_once(self):
        tag,subs,method=representative([22,3,3,0],22)
        self.assertEqual((tag,subs,method),(22,[3],'대표테마'))
        p=[dict(id=0,name='부문',won=100)]
        rr=[dict(parent=0,won=100,ref='A',method=method,tag=tag,sub_tags=subs)]
        a=ledger(p,rr,[dict(won=-10,ref='B')],90)
        self.assertEqual((a['assigned'],a['net'],a['company']['gap']),(100,90,0))
        self.assertEqual(a['parents'][0]['status'],'상위액 유지')

    def test_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            p=freeze(folder,{'test':True})
            self.assertTrue(read_frozen(p)['test'])
            (p/'frozen.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'해시'):evaluate(p)
            self.assertFalse((p/'evaluation').exists())

    def test_route(self):
        import random20 as m
        from types import SimpleNamespace
        t=SimpleNamespace(grid=[],cells={'R1C1':'item'})
        item=dict(id=0,scope='full',primary=22,secondary=[3],why='actual activity',evidence='T1:R1C1')
        state=dict(found={},ts={'T1':t},ctx={'parents':[dict(won=100,name='부문',refs=['T1:R2C1'])]},
                   decision=dict(answer=dict(items=[item]),opened=['T1'],shown={'T1':['R1C1']}),
                   pending=[0],ranked={0:[3,22]},stage=1)
        first=m.verify(state)
        self.assertEqual(first['pending'],[0])
        second=m.verify(dict(state,stage=2))
        self.assertEqual(second['found'][0][0]['sub_tags'],[3])
        item.update(scope='partial',single=3)
        self.assertFalse(m.verify(dict(state,stage=2))['found'])
        item.update(scope='full',evidence='T1:R2C1')
        self.assertFalse(m.verify(dict(state,stage=2))['found'])


if __name__=='__main__':
    unittest.main()

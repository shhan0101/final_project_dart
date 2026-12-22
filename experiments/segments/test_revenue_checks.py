import unittest
from unittest.mock import patch
from revenue_checks import plan,reconcile

def run(groups,adjustments=(),target=200):
    pp=[dict(id=i,refs=['T1:R2C'+str(i+1)],name=str(i),won=100,basis='조정 포함',table='T1') for i in range(len(groups))]
    entries={str(i):[dict(v=v,parent=i,split=len(g)>1,ref=f'T2:R{i}C{j}') for j,v in enumerate(g)] for i,g in enumerate(groups)}
    with patch('revenue_checks.paired',side_effect=lambda p,a,t:p['name']==a['name']):
        x=plan(dict(parents=pp,adjustments=list(adjustments)),{})
    return reconcile(x,entries,target,[],True)

class Checks(unittest.TestCase):
    def test_offset(self):
        x=run([[50,54],[50,46]])
        self.assertEqual(x['child_total'],200)
        self.assertEqual(x['absolute_pct'],4)
        self.assertEqual(x['status'],'검토')

    def test_max(self):
        x=run([[50,55],[100]])
        self.assertEqual(x['max_pct'],5)
        self.assertEqual(x['items'][0]['status'],'검토')
        self.assertEqual(x['items'][1]['status'],'세분화 불필요')

    def test_once(self):
        x=run([[100],[100]],[dict(name='0',ref='T3:R1C1',won=-10),dict(name='기타조정',ref='T3:R1C2',won=-30)],160)
        self.assertEqual((x['allocated'],x['orphan'],x['items'][0]['net'],x['child_total']),(-10,-30,90,160))
        self.assertIsNone(x['absolute_pct'])

    def test_reused(self):
        a=dict(name='공통',ref='T3:R1C1',won=-10)
        with self.assertRaises(ValueError):run([[100],[100]],[a,a])

    def test_missing(self):
        self.assertEqual(run([[100]],target=None)['status'],'비교 불가')

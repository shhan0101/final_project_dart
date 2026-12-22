import unittest
from unittest.mock import patch
import run_review as app
import review_roles as role


class Cases(unittest.TestCase):
    def test_different_business(self):
        p=dict(id=0,name='제품',refs=['T5:R1C1'],won=70000000)
        b=dict(id=1,name='사업부문 B2',refs=['T5:R2C1'],won=2120000)
        self.assertEqual(app.sibling(p,[p,b],'B2 소계',2000000,'T4:R9C2',1000000),b)
        self.assertIsNone(app.sibling(p,[p,b],'C3 소계',2000000,'T4:R9C2',1000000))
        self.assertIsNone(app.sibling(p,[p,b],'B2 소계',3500000,'T4:R9C2',1000000))
        self.assertEqual(app.sibling(p,[p,b],'C3',2120000,'T5:R2C1',1),b)

    def test_sub_agent(self):
        rows=[dict(id=0,tag=5,ambiguous=False),dict(id=1,tag=2,ambiguous=True,business='ABC',reason='혼합 사업',label='ABC')]
        links=[dict(tag=t,source='T1',quote=q,why='사업 설명') for t,q in [(2,'ABC'),(5,'미확인'),(6,'ABC'),(6,'ABC')]]
        with patch.object(role.g,'luna',return_value={'items':[dict(id=1,secondary=links,why='검토 완료')]}) as mock:
            state=dict(c='sample',ctx=dict(company='예시',parents=[]),ts={},primary=rows,evidence={'T1':'ABC'})
            result=role.secondary(state)['supplemental']
            self.assertEqual([r['id'] for r in mock.call_args.args[-1]['rows']],[1])
            self.assertEqual([r['tag'] for r in result[1]['links']],[6])
            self.assertEqual(rows[1]['tag'],2)
            self.assertEqual(role.secondary({'primary':rows[:1]}),{'supplemental':{}})
            self.assertEqual(mock.call_count,1)

    def test_cannot_change_amount_or_primary(self):
        self.assertEqual(role.parse({'items':[dict(id=0,why='대표 변경',primary=8,won=15,secondary=[])]},role.Decision),{})

if __name__=='__main__':
    unittest.main()

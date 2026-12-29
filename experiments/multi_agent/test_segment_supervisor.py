import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from . import revenue_supervisor as rs
from .segment_supervisor import SegmentSession
from . import test_batch_search_supervisor as fixtures


class SegmentTests(TestCase):
    def test_role_models_product_fallback_and_segment_limits(self):
        for clue,segment in [('',False),('복수 보고부문',False),('부문표',True)]:
            fixture=fixtures.BatchSearchTests().session(count=3)
            cfg=dict(fixture.cfg,supervisor_model='gpt-6-sol',model='gpt-6-luna',segment_attempt_limit=2)
            session=SegmentSession.__new__(SegmentSession)
            session.__dict__.update(fixture.__dict__)
            session.cfg=cfg
            session.client=('luna','sol')
            session.dest=Path('dummy')
            roles=[]
            def decide(client,prompt,payload,schema,role,limit):
                self.assertEqual(client,'sol' if role=='supervisor' else 'luna')
                roles.append(role)
                if role=='supervisor':
                    actions=schema['properties']['action']['enum']
                    action=actions[0] if not payload['root'] else 'finish'
                    accepted=[schema['properties']['accepted']['items']['enum'][0]] if action=='detail' else ['C1_1'] if action=='finish' and not payload['root'] else []
                    ans=dict(action=action,instruction='제품',keywords=[],reason='확인',accepted=accepted)
                elif role=='search':
                    if payload['root']:
                        self.assertEqual(payload['catalog'][0][0],'T1')
                    ans=dict(tables=['T1' if roles.count('search')==1 or payload['root'] else 'T2'],query='',reason='확인')
                elif role=='select':
                    first=roles.count('select')==1
                    group=dict(parent='ALL',level='PRODUCT' if first else 'SEGMENT',
                               table='T1' if first else 'T2',reason='확인',
                               items=[dict(label=f'R{i}C1',value=f'R{i}C2',adjustment=False) for i in (2,3)])
                    ans=dict(groups=[group] if first or segment else [],segment_clue=clue,reason='확인')
                else:
                    ans=dict(groups=[],reason='확인')
                return dict(status='completed',output=json.dumps(ans),usage=dict(total_tokens=1))
            with patch.object(rs,'decide',side_effect=decide),patch.object(rs,'save'):
                result=session.execute()
            self.assertEqual(result['segment_attempts'],2 if clue else 1)
            self.assertEqual(result['result']['level'],'SEGMENT' if segment else 'PRODUCT')
            self.assertEqual(result['product_tables'],['T1'])

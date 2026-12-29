from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
import json

from . import revenue_supervisor as rs
from .batch_search_supervisor import BatchSearchSession


class BatchSearchTests(TestCase):
    def session(self, parents=None, count=1):
        numeric = ('<P>(단위: 천원)</P><TABLE><TR><TH>품목</TH><TH>당기 누적 매출액</TH></TR>'
                   '<TR><TD>렌즈</TD><TD>70</TD></TR><TR><TD>센서</TD><TD>30</TD></TR></TABLE>')
        info = '<TABLE><TR><TH>주요회사</TH></TR><TR><TD>가상광학</TD></TR></TABLE>'
        raw = (numeric*count + info*19).encode()
        r = dict(company='테스트',code='000000',total=100000,precision=1,
                 scope='연결',currency='KRW',parents=parents or [],filing_sha=sha256(raw).hexdigest())
        with patch.object(rs,'original_bytes',return_value=raw), patch.object(rs,'check_handoff'):
            return BatchSearchSession(r,None,dict(rounds=4,token_budget=100000),None)

    def test_one_table_no_extra_model_call(self):
        s = self.session()
        with patch.object(s,'ask',return_value=dict(tables=['T1'],reason='충분',query='')) as ask:
            ids,_=s.search(dict(plan=dict(instruction='제품',keywords=[]),root=[]))
        self.assertEqual(ids,['T1'])
        self.assertEqual(ask.call_count,1)

    def test_new_metadata_and_retained_table_share_four_slots(self):
        s = self.session(count=32)
        def find(role,prompt,payload,schema,limit):
            ids = [v[0] for v in payload['catalog']]
            self.assertEqual(schema['properties']['tables']['maxItems'],4)
            if 'query' in schema['properties']:
                self.assertEqual(len(ids),32)
                return dict(tables=['T1'],reason='관계표 필요',query='가상광학')
            self.assertEqual(len(ids),17)
            self.assertEqual(ids[0],'T1')
            self.assertEqual(len(set(ids[1:]) & set(s.trace['initial'])),0)
            return dict(tables=ids[:5],reason='추가 근거')
        with patch.object(s,'ask',side_effect=find) as ask:
            ids,_ = s.search(dict(plan=dict(instruction='제품',keywords=[]),root=[]))
        self.assertEqual(ask.call_count,2)
        self.assertEqual(ids,['T1','T33','T34','T35'])
        self.assertEqual(s.seen,{})

    def test_no_extra_matches_preserves_first_choice(self):
        s = self.session()
        with patch.object(s,'ask',return_value=dict(tables=['T1'],query='없는근거',reason='후보')) as ask:
            ids,_=s.search(dict(plan=dict(instruction='제품',keywords=[]),root=[]))
        self.assertEqual(ids,['T1'])
        self.assertEqual(ask.call_count,1)

    def test_joint_retry_and_direct_product_path(self):
        for direct in [False,True]:
            parents=[dict(name=n,krw=v,table='T99',unit='천원',value=f'R{i}C2',adjustment=False)
                     for i,(n,v) in enumerate([('광학',70000),('기계',30000)],1)]
            session=self.session(None if direct else parents,2)
            roles=[]
            def decide(client,prompt,payload,schema,role,limit):
                roles.append(role)
                if role=='supervisor':
                    times=len(payload['rounds'])
                    retry=not direct and times==1
                    ids=[x['id'] for x in payload['candidates']]
                    action=('select' if direct else 'detail') if not times else 'detail' if retry else 'finish'
                    ans=dict(action=action,accepted=ids if action=='finish' else [],reason='확인',
                             instruction='당기 매출',keywords=[],targets=['S2'] if retry else [],reuse=[])
                elif role=='search':
                    opts=[p[0] for p in payload['catalog']]
                    if 'T1' in payload['already_seen']:
                        self.assertNotIn('T1',opts)
                    ans=dict(tables=[opts[0]],query='',reason='선택')
                else:
                    tid=payload['tables'][0]['id']
                    if not direct:
                        self.assertEqual(payload['targets'],['S1','S2'] if tid=='T1' else ['S2'])
                    sid='ALL' if direct else 'S1' if tid=='T1' else 'S2'
                    rows=[2,3] if direct else [2] if tid=='T1' else [3]
                    ans=dict(reason='추출',groups=[dict(parent=sid,level='PRODUCT',table=tid,
                        link_table='' if direct else tid,link='' if direct else 'R2C1',reason='근거',
                        items=[dict(label=f'R{i}C1',value=f'R{i}C2',adjustment=False) for i in rows])])
                return dict(status='completed',output=json.dumps(ans),usage=dict(total_tokens=1))
            with patch.object(rs,'decide',side_effect=decide), patch.object(rs,'save'):
                session.dest=Path('dummy')
                result=session.execute()['result']
            self.assertEqual(result['gap'],0)
            if direct:
                self.assertEqual(result['level'],'PRODUCT')
                self.assertEqual(roles.count('select'),1)
            else:
                self.assertEqual(result['segment_status'],dict(S1='ACCEPTED',S2='ACCEPTED'))
                self.assertEqual(roles.count('detail'),2)

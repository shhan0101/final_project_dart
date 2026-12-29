"""Synthetic DART cells and recorded-shape model responses. No network."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch
import json

from . import revenue_supervisor as rs
from .parallel_supervisor import ParallelSession


def table(rows):
    return ('<P>(단위: 천원)</P><TABLE><TR><TH>사업부문</TH><TH>당기 누적 매출액</TH></TR>' +
            ''.join(f'<TR><TD>{name}</TD><TD>{amount}</TD></TR>' for name, amount in rows)
            + '</TABLE>')


class ParallelTests(TestCase):
    def setUp(self):
        self.data = (table([('전사', 200)]) + table([('광학',100),('소재',100)]) +
                     table([('렌즈',71),('수지',70),('수지',85),('복합제품',200)])).encode()
        self.parents = [dict(name=name, table='T2', value=f'R{i}C2', adjustment=False,
                             unit='천원', krw=100000) for i,name in enumerate(['광학','소재'],2)]
        self.row = dict(code='000000',company='테스트',scope='연결',currency='KRW',total=200000,
                        precision=1000,parents=[],filing_sha=sha256(self.data).hexdigest(),
                        total_source=dict(table='T1',cell='R2C2',scale=1000,unit='천원'))
        self.count = Counter()
        self.barrier = Barrier(2)
        self.fail_selection = False
        self.stop_after_first = False
        self.reject_first = False

    def respond(self, client, prompt, payload, schema, role, limit):
        sid = payload.get('target')
        self.count[role,sid] += 1
        if role == 'supervisor':
            ids = [c['id'] for c in payload['candidates']]
            self.assertEqual(schema['properties']['action']['enum'], ['select','detail','finish'])
            self.assertEqual(payload['total'], 200000)
            targets = []
            assume = False
            if self.reject_first and not payload['rounds'] and 'error' not in payload:
                action = 'finish'
            elif not payload['root']:
                assume = not ids and len(payload['rounds']) == 2
                action = 'detail' if ids or assume else 'select'
                targets = ['S1'] if assume else ['S1','S2'] if ids else []
            else:
                covered = {c['parent'] for c in payload['candidates']}
                targets = [p['id'] for p in payload['root'] if p['id'] not in covered]
                if self.stop_after_first and covered:
                    targets = []
                action = 'detail' if targets else 'finish'
                if targets:
                    ids = []
            answer = dict(action=action, instruction='테스트', keywords=[], accepted=ids,
                          targets=targets, assume_single=assume, reason='테스트')
        elif role == 'search':
            answer = dict(tables=['T3' if sid else 'T2'],reason='근거')
        else:
            if role == 'select':
                indices = [2,3] if not self.fail_selection else [2,2]
            elif payload['origin'] == 'assumed_single':
                indices = [5]
            else:
                if self.count[role,sid] == 1:
                    self.barrier.wait(timeout=4)
                indices = [2 if sid=='S1' else 3 if self.count[role,sid]==1 else 4]
            fields = schema['properties']['groups']['items']['properties']
            assert fields['parent']['enum'] == [sid or 'ALL']
            answer = dict(reason='근거',groups=[dict(parent=sid or 'ALL', table='T3' if sid else 'T2',
                level=fields['level']['enum'][0], link_table='T3',link=f'R{indices[0]}C1',
                items=[dict(label=f'R{i}C1',value=f'R{i}C2',adjustment=False) for i in indices],
                reason='근거')])
        return dict(output=json.dumps(answer),status='completed',usage=dict(total_tokens=1))

    def run_case(self):
        with TemporaryDirectory() as tmp, patch.object(rs,'original_bytes',return_value=self.data), \
             patch.object(rs,'check_handoff'), patch.object(rs,'decide',side_effect=self.respond):
            session = ParallelSession(self.row,None,dict(rounds=4,token_budget=1000),Path(tmp))
            state = session.execute()
            self.assertEqual(session.used, sum(self.count.values()))
            self.assertEqual(len(set(c['file'] for c in session.calls)), session.used)
            return state

    def test_xbrl_parallel_only_retry_at_threshold(self):
        self.row['parents'] = self.parents
        state = self.run_case()
        self.assertEqual(state['result']['origin'],'xbrl')
        self.assertEqual([h['target'] for h in state['history']], ['S1','S2','S2'])
        self.assertIn('30%', state['history'][1]['checks'][0][-1])
        self.assertEqual([c['residual'] for c in state['result']['details']], [29000,15000])

    def test_disclosure_then_detail(self):
        state = self.run_case()
        self.assertEqual(state['result']['origin'],'disclosure')
        self.assertEqual(self.count['select',None],1)
        self.assertEqual(len(state['result']['details']),2)

    def test_supervisor_can_keep_parent_instead_of_retrying(self):
        self.row['parents'] = self.parents
        self.stop_after_first = True
        state = self.run_case()
        self.assertEqual([p['action'] for p in state['decisions']], ['detail','finish'])
        self.assertEqual(len(state['result']['details']), 1)
        self.assertEqual(len(state['result']['parents']), 2)

    def test_invalid_finish_is_returned_to_supervisor(self):
        self.row['parents'] = self.parents
        self.reject_first = True
        state = self.run_case()
        self.assertEqual(self.count['supervisor',None], len(state['decisions']) + 1)
        self.assertEqual(state['decisions'][0]['action'], 'detail')

    def test_assumption_only_after_two_failed_attempts(self):
        self.fail_selection = True
        state = self.run_case()
        self.assertEqual(self.count['select',None],2)
        self.assertEqual(state['result']['origin'],'assumed_single')
        self.assertTrue(state['result']['parents'][0]['assumed_single'])
        self.assertEqual(state['result']['details'][0]['gap'],0)

import unittest
from unittest.mock import Mock
from segment_gate import gate, handoff
from run_segment_gate import DEFAULT_RUN, DEST, FOLDER, KEY, pinned, prepare


class GateTests(unittest.TestCase):
    def test_branches(self):
        private = {1:('T3','aaa',[]), 2:('T5','bbb',[]), 3:('T7','aaa',[])}
        public = {'기업 정보':[], '사업의 개요':'', '표':[{'번호':i} for i in private]}
        ask = Mock(side_effect=[0,2])
        self.assertEqual(gate(1,public,private,ask),(2,'reselected'))
        self.assertEqual(ask.call_args.args[2],[0,2])
        for invalid in [1, 3, False, 2.0, 999]:
            with self.assertRaises(ValueError):
                gate(1,public,private,Mock(side_effect=[0,invalid]))
        public['표'] = public['표'][:1]
        ask = Mock(return_value=0)
        self.assertEqual(gate(1,public,{1:private[1]},ask),(1,'unconfirmed'))
        ask.assert_called_once()

    @unittest.skipUnless((DEST/f'frozen-{DEFAULT_RUN}.json').exists(), 'Optional local 50-filing fixture')
    def test_frozen_50_routes_with_simulated_answers(self):
        rows = pinned(DEST / f'frozen-{DEFAULT_RUN}.json', DEFAULT_RUN)['results']
        packets = pinned(FOLDER / f'packets-{KEY}.json', KEY)['packets']
        self.assertEqual(len(rows),50)
        for row, packet in zip(rows, packets, strict=True):
            public, private = prepare(packet)
            n = row['number']
            ask = Mock(return_value=n)
            result = handoff(row, public, private, ask)
            self.assertEqual(result['status'],'kept')
            ask.assert_called_once()
            self.assertEqual(ask.call_args.args[2],[0,n])
            self.assertEqual([x['번호'] for x in ask.call_args.args[1]['표']],[n])
            ask = Mock(return_value=0)
            result = handoff(row, public, private, ask)
            self.assertEqual(result['status'],'unconfirmed')
            self.assertEqual(result['raw'],row['raw'])
            self.assertEqual(result['next_step'],'find_segment_evidence')
            remaining = [i for i in private if private[i][1]!=row['raw']]
            if remaining:
                self.assertEqual(ask.call_count,2)
                self.assertEqual([x['번호'] for x in ask.call_args.args[1]['표']],remaining)
                for other in remaining:
                    result = handoff(row,public,private,Mock(side_effect=[0,other]))
                    self.assertEqual(result['status'],'reselected')
                    self.assertEqual((result['table'],result['raw']),private[other][:2])
                    self.assertEqual(result['number'],other)

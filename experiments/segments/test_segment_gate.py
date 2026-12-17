import unittest
from unittest.mock import Mock
from segment_gate import gate, handoff
from run_segment_gate import DEFAULT_RUN, DEST, FOLDER, KEY, pinned, prepare


from segment_gate import decide, CHECK, RESELECT, FINAL, ModelFailure


class GateTests(unittest.TestCase):
    def simulate(self, answers, texts='abcde'):
        private={i:(f'T{i}',t,[]) for i,t in enumerate(texts,1)}
        public={'기업 정보':[], '사업의 개요':'', '표':[{'번호':i} for i in private]}
        ask=Mock(side_effect=answers)
        s=decide(0,public,private,ask,'select')
        self.assertEqual(s['call_count'],ask.call_count)
        self.assertLessEqual(ask.call_count,7)
        self.assertLessEqual(s['reselect_count'],2)
        self.assertIn(s['current'],private)
        for c in ask.call_args_list:
            if c.args[0] in (FINAL,RESELECT):
                self.assertNotIn(0,c.args[2])
        return s,ask.call_args_list

    def test_abstain_then_verify(self):
        s,c=self.simulate([0,3,3])
        self.assertTrue(s['verified'])
        self.assertFalse(s['force_mode'])
        self.assertEqual([a.args[0] for a in c],['select',RESELECT,CHECK])

    def test_duplicate_and_second_pass(self):
        s,c=self.simulate([1,0,3,0,4,4],'aabcd')
        self.assertEqual(c[2].args[2],[3,4,5])
        self.assertEqual(c[4].args[2],[4,5])
        self.assertTrue(s['verified'])
        self.assertFalse(s['force_mode'])

    def test_limit_then_force(self):
        s,c=self.simulate([1,0,2,0,3,0,1])
        self.assertEqual(s['call_count'],7)
        self.assertEqual(s['force_reason'],'limit')
        self.assertFalse(s['verified'])
        self.assertEqual(c[-1].args[0],FINAL)
        self.assertEqual(c[-1].args[2],[1,2,3,4,5])

    def test_exhaustion(self):
        s,c=self.simulate([1,0,0,2],'ab')
        self.assertEqual(s['force_reason'],'exhausted')
        self.assertEqual([x.args[0] for x in c],['select',CHECK,CHECK,FINAL])
        s,c=self.simulate([1,0],'a')
        self.assertEqual(s['force_reason'],'exhausted')
        self.assertEqual(len(c),2)

    def test_invalid_ids_and_model_failure(self):
        for value in (0,6,False,2.0,ModelFailure('transport')):
            s,c=self.simulate([0,value,0])
            self.assertTrue(s['fallback'])
            self.assertEqual(s['force_reason'],'model_error')

    @unittest.skipUnless((DEST/f'frozen-{DEFAULT_RUN}.json').exists(), 'Optional local 50-filing fixture')
    def test_frozen_50_routes_with_simulated_answers(self):
        rows = pinned(DEST / f'frozen-{DEFAULT_RUN}.json', DEFAULT_RUN)['results']
        packets = pinned(FOLDER / f'packets-{KEY}.json', KEY)['packets']
        for row, packet in zip(rows, packets, strict=True):
            public, private = prepare(packet)
            n = row['number']
            ask = Mock(return_value=n)
            result = handoff(row, public, private, ask)
            self.assertEqual(result['status'],'kept')
            ask.assert_called_once()
            self.assertEqual(ask.call_args.args[2],[0,n])
            remaining = [i for i in private if private[i][1]!=row['raw']]
            if remaining:
                other=remaining[-1]
                result=handoff(row,public,private,Mock(side_effect=[0,other,other]))
                self.assertEqual(result['status'],'reselected')
                self.assertEqual((result['table'],result['raw']),private[other][:2])

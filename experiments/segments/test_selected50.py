"""Offline regression checks. No inference and no sales answer file."""
import unittest,csv
from select_only50 import OUT,read,TableSelection,candidates
from table_search50 import Filing
from extract_selected import extract,extract_choice,single_segment

class Selected(unittest.TestCase):
    def test_xml_replay(self):
        paths=list((OUT/'choices').glob('*.json'))
        self.assertEqual(len(paths),50)
        for p in paths:
            a=read(p)
            with self.subTest(company=a['company']):
                choice=TableSelection.model_validate({k:a[k] for k in ('table_id','reason')})
                self.assertIn(choice.table_id,read(candidates(p.name))['selection_input']['pages'])
                f=Filing(a['code'],a['receipt'])
                self.assertEqual(f.sha,a['sha'])
                t=f.tables[choice.table_id]
                stored=read(OUT/p.name)
                if stored['error']:
                    with self.assertRaisesRegex(ValueError,'지역 또는 고객'):extract(t)
                    continue
                ids=read(candidates(p.name))['selection_input']['pages']
                result=extract_choice(f,t.id,ids)
                if stored.get('fallback'):
                    with self.assertRaisesRegex(ValueError,'지역 또는 고객'):extract(t)
                    for key in ('label_table','table'):
                        self.assertIsNone(single_segment(f,set(ids)-{stored['extracted'][0][key]}))
                    t=f.tables[result['table_id']]
                cells=result['extracted']
                self.assertEqual(len(cells),len(set(x['value'] for x in cells)))
                for x in cells:
                    x['section']=f.sections[t.section][0]
                    self.assertNotIn('dTQQ',x['context'])
                    self.assertNotIn('PFY',x['context'])
                self.assertEqual(cells,stored['extracted'])
    def test_exports(self):
        page=(OUT/'index.html').read_text(encoding='utf8')
        self.assertEqual(page.count('<details data-status='),50)
        with (OUT/'segments.csv').open(encoding='utf-8-sig') as f:
            rows=list(csv.DictReader(f))
        for p in (OUT/'choices').glob('*.json'):
            a=read(OUT/p.name)
            self.assertEqual(sum(int(r['금액_원']) for r in rows if r['코드']==a['code']),sum(x['krw'] for x in a['extracted']))
if __name__=='__main__':unittest.main()

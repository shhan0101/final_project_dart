import unittest
from verify_routing100 import DEST,OUT,read,Filing,hashlib
from verify_selected import checked_output

class Checks(unittest.TestCase):
    def test_saved(self):
        manifest=read(DEST/'manifest.json')
        self.assertEqual(len(manifest),100)
        for c,digest in manifest.items():
            p=DEST/(c+'.json')
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),digest)
            expected=read(p)
            a=read(OUT/p.name)
            if not a['table']:continue
            t=Filing(c,a['receipt']).tables[a['table']]
            check=checked_output(t,a['cells'])
            for k in ('state','cells','amount','ref','diff'):
                self.assertEqual(expected[k],check['verification'][k],a['company'])
            if a['company'] in ('태성','JB금융지주','케이뱅크','솔루스첨단소재','이랜텍'):
                self.assertFalse(check['verified_cells'])
            if a['company']=='일진하이솔루스':
                self.assertEqual(len(check['verified_cells']),2)
                self.assertEqual(expected['amount'],75027553000)
                for cells in (a['cells']*2,[dict(a['cells'][0],krw=0)],[],[dict(a['cells'][0],value='R999C999')]):
                    self.assertFalse(checked_output(t,cells)['verified_cells'])
if __name__=='__main__':unittest.main()

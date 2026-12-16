from select_only50 import OUT,read,save,candidates
from table_search50 import Filing
from extract_selected import extract_choice
import hashlib
def run():
    manifest={}
    for path in sorted((OUT/'choices').glob('*.json')):
        a=read(path)
        assert not a['pending'] and not a.get('error')
        f=Filing(a['code'],a['receipt'])
        assert a['sha']==f.sha and a['table_id'] in read(candidates(path.name))['selection_input']['pages']|{'NONE':None}
        t=f.tables.get(a['table_id'])
        try:
            if not t:raise ValueError('표 미선택')
            a['selected_id']=a['table_id']
            a.update(extract_choice(f,t.id,read(candidates(path.name))['selection_input']['pages']))
            for r in a['extracted']:r['section']=f.sections[f.tables[r['table']].section][0]
            a['error']=''
        except (ValueError,StopIteration) as exc:
            a.update(error=str(exc) or '구조 불명',extracted=[],layout='',scope='불명',period='불명',basis='불명')
        dest=OUT/path.name
        save(dest,a)
        manifest[path.name]=hashlib.sha256(dest.read_bytes()).hexdigest()
        print(a['company'],a['error'] or a['scope'],','.join(('△' if r['kind']=='조정' else '')+r['name'][:6] for r in a['extracted']))
    assert len(manifest)==50
    save(OUT/'manifest.json',manifest)

if __name__=='__main__':run()

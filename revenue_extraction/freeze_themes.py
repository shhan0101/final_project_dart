"""Finalize immutable theme batches before making any evaluation data available."""
import sys
from hashlib import sha256
from pathlib import Path
from theme30 import THEME, guard, trial, folder, read, save


def freeze(dest):
    from match_themes import is_other_label
    out = dest/'final_themes'
    paths = {}
    items = {}
    source, = dest.glob('config-*/frozen-*.json')
    companies = {r['code']: r for r in read(source)['results']}
    for tag in ('theme30','product_themes'):
        batch=dest/tag
        manifest,=batch.glob('frozen-*.json')
        data=read(manifest)
        settings=read(batch/data['settings'])
        if settings['source']!=source.name:
            raise ValueError(tag)
        for code,name in settings.get('compositions',{}).items():
            read(dest/'composition'/code/name)
        paths[tag]=manifest.name
        for name in data['files']:
            result=read(batch/name)
            row=companies[result['code']]
            if result['filing_sha']!=row['filing_sha'] or result['receipt']!=row['receipt']:
                raise ValueError(name)
            for item in result['mappings']:
                sid=item['segment_id']
                if sid in items:
                    raise ValueError(sid)
                if is_other_label(item['segment_name']):
                    item.update(theme='기타',subs=[],reason='공시 항목명 기준 기타 고정',evidence=None)
                items[sid]=item
    result=dict(source=source.name,batches=paths,mappings=items,
                scripts={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),THEME/'match_themes.py']})
    return save(out,'frozen',result)


if __name__=='__main__':
    trial.LIVE=False
    sys.addaudithook(guard)
    sys.path.insert(0,str(THEME))
    print(freeze(folder()))

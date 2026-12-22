"""Export all tables containing literal TQA amount variants for a frozen trial."""
import csv, io, json, sys, re, zipfile
from hashlib import sha256
from pathlib import Path
from all_table_candidates import ROOT, OUT, guard
from revenue_text_search import find_tables, source

def checked(path,digest):
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=digest:
        raise ValueError(path)
    return raw

def export(key,pk):
    if any(not re.fullmatch('[a-f0-9]{64}',s) for s in (key,pk)):
        raise ValueError('input digest')
    folder=OUT/key/'trial50'
    info=json.loads(checked(folder/('packets-'+pk+'.json'),pk))
    if info['run']!=key:raise ValueError('different batch')
    companies={x['payload']['code']:x for x in info['packets']}
    records=map(json.loads,checked(folder.parent/'filings.jsonl',key).splitlines())
    rows=[]
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for f in records:
            c=f['code']
            if c not in companies:continue
            packet=companies[c]
            p=packet['payload']
            if f['sha']!=packet['sha'] or p['receipt']!=f['receipt'] or f['statement']['TQA']!=p['total_won']:
                raise ValueError(c)
            xml=checked(ROOT/c/(f['receipt']+'.xml'),f['sha']).decode('utf-8-sig')
            old={g['table'] for g in f['candidates']}
            offered=set(p['tables'])|{m['dropped']['table'] for m in packet.get('merged',[])}
            raw={o['table'] for o in p['amount_options']}
            for t in find_tables(xml,p['total_won']):
                k=t['table']
                if k not in offered|raw:raise ValueError('unlisted table')
                path=c+'/'+k+'.xml'
                archive.writestr(path,source(xml,t))
                rows.append(dict(종목코드=c,회사=f['name'],접수번호=f['receipt'],전사누적원=p['total_won'],표=k,
                                 시작행=xml.count('\n',0,t['start'])+1,일치표기=' / '.join(dict.fromkeys(a['raw'] for a in t['hits'])),
                                 기존후보=k in old,기존전달=k in offered,원문번호추가=k in raw,파일=path,SHA256=t['sha']))
        text=io.StringIO(newline='')
        w=csv.DictWriter(text,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        index=text.getvalue().encode('utf-8-sig')
        archive.writestr('index.csv',index)
    with zipfile.ZipFile(buf) as z:
        for r in rows:
            if sha256(z.read(r['파일'])).hexdigest()!=r['SHA256']:raise ValueError(r['파일'])
    dest=folder/('amount-tables-'+pk[:12])
    dest.mkdir(exist_ok=True)
    (dest/'index.csv').write_bytes(index)
    (dest/'tables.zip').write_bytes(buf.getvalue())
    print(dest,len(rows),len(set(r['종목코드'] for r in rows)),sum(not r['기존후보'] for r in rows),sum(r['원문번호추가'] for r in rows))
    print('max input',max(len(json.dumps(t['payload'],ensure_ascii=False)) for t in companies.values()))

if __name__=='__main__':
    sys.addaudithook(guard)
    export(*sys.argv[1:])

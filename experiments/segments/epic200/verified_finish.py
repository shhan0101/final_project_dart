"""Offline final validation, DART snapshot, then benchmark and review."""
from collections import defaultdict,Counter
from contextlib import closing
import sqlite3,json,re
from verified_tables import DEST,check,load,sha,dump,ROOT,D,tables,read,c,number
from verified_agent import Answer,fingerprint
from summarize import estimate
import filing_first as ff

def rank(p):
    # Classification is advisory; deterministic tie breaking, never use Epic.
    actual=p['kind'] in ('operating','product','service')
    official='부문' in p['title'] and p['method'] in ('TAGGED','NET_COLUMNS','EXTERNAL')
    return (actual,len(p['roots'])>1,official and p['kind']=='operating',
            p['kind']=='unclear' and '주요 제품' in p['title'],
            p['method'] in ('TAGGED','NET_COLUMNS','EXTERNAL'),
            not any(z['krw'] for z in p['bridges']),len(p['roots']),-p['table'])

def classify(x,answer):
    labels=defaultdict(set);flags=[]
    if answer:
        for z in answer.classes:
            if 1<=z.plan<=len(x['plans']):labels[z.plan].add(z.kind)
            else:flags.append('CLASS_REVIEW')
    else:flags.append('AI_UNAVAILABLE')
    for i,p in enumerate(x['plans'],1):
        if len(labels[i])==1:p['kind']=next(iter(labels[i]))
        else:
            flags.append('CLASS_REVIEW')
            names=[z['name'] for z in p['roots']]
            p['kind']='entity' if any(re.search(r'㈜|\(주\)|종속회사|Inc\.',n) for n in names) else 'unclear'
        p['links']=[]
    for z in (answer.links if answer else []):
        if not 1<=z.plan<=len(x['plans']):continue
        p=x['plans'][z.plan-1]
        if not (1<=z.root<=len(p['roots']) and 1<=z.evidence<=len(p['excerpt'])):continue
        e=p['excerpt'][z.evidence-1];root=p['roots'][z.root-1]
        if not z.item.strip() or z.item not in e or root['name'] not in e or z.item==root['name']:continue
        link=dict(parent=root['name'],item=z.item,brands=[s for s in z.brands if s.strip() and s in e],excerpt=e)
        if link not in p['links']:p['links'].append(link)
    return sorted(set(flags))

def refine_children(t,kids):
    # A merged sales-type cell can span several distinct product lines.
    if len(kids)<2 or len(set(k.get('label_cell') for k in kids))!=1:return
    if not all(len(k['cells'])==1 and not k['children'] for k in kids):return
    cols={j for row in t.grid[:2] for j,key in enumerate(row) if c.compact(t.cells[key])=='품목'}
    if len(cols)!=1:return
    col=cols.pop()
    labels=[]
    for kid in kids:
        key=kid['cells'][0].split(':')[1]
        found={row[col] for row in t.grid if key in row and len(row)>col}
        if len(found)!=1:return
        labels.append(found.pop())
    names=[t.cells[k].strip() for k in labels]
    if len(set(names))==len(kids) and all(re.search('[가-힣A-Za-z]',s) for s in names):
        for kid,name,key in zip(kids,names,labels):
            kid.update(name=name,label_cell=f'T{t.number}:{key}')

def verify(x,report):
    ts={t.number:t for t in tables(report,{p['table'] for p in x['plans']})}
    for p in x['plans']:
        t=ts[p['table']]
        if not check(p['roots'],p['bridges'],x['target']):raise ValueError('total or duplicate')
        def verify_node(z):
            if 'label_cell' in z and t.cells[z['label_cell'].split(':')[1]].strip()!=z['name'].strip():raise ValueError('label')
            if any(k.split(':')[0]!='T'+str(t.number) for k in z['cells']):raise ValueError('table')
            if sum(number(t,k.split(':')[1]) for k in z['cells'])!=z['krw']:raise ValueError('cell')
            if z['children']:
                refine_children(t,z['children'])
                keys=[k for kid in z['children'] for k in kid['cells']]
                if len(keys)!=len(set(keys)) or abs(sum(k['krw'] for k in z['children'])-z['krw'])>t.scale*len(keys):raise ValueError('children')
            for kid in z['children']:verify_node(kid)
        for z in p['roots']+p['bridges']:verify_node(z)
        net=sum(z['krw'] for z in p['roots']+p['bridges'])
        if abs(net-x['target'])>t.scale*(len(p['roots'])+len(p['bridges'])+1):raise ValueError('scale')

def run():
    data=load(DEST/'candidates.json')
    reports={r['receipt']:r for r in read(ROOT/'results/2026Q3/reports.csv')}
    out=[];cost=0;flags={};tokens=Counter()
    for x in data:
        code=x['code'];file=DEST/(code+'.response.json')
        answer=None
        if file.exists():
            res=load(file)
            if fingerprint(x)!=res['digest']:raise ValueError(code)
            cost+=estimate(res['usage'])
            for k in ['input_tokens','output_tokens']:tokens[k]+=res['usage'][k]
            if res['status']=='completed':answer=Answer.model_validate_json(res['text'])
        flags[code]=classify(x,answer)
        verify(x,reports[x['receipt']])
        if not x['plans']:
            flags[code].append('CHECK_DART')
            out.append(dict(code=code,name=x['name'],receipt=x['receipt'],target=x['target'],net=None,roots=[],bridges=[],
                dart_check='CHECK_DART',method='NO_VERIFIED_TABLE',multiple_tables=False,table=None,kind='unclear',links=[]))
            continue
        p=max(x['plans'],key=rank)
        if p['kind']=='unclear':flags[code].append('CLASS_REVIEW')
        if p['kind'] in ('account','entity','region'):flags[code].append('NON_BUSINESS_AXIS')
        net=sum(z['krw'] for z in p['roots']+p['bridges'])
        out.append(dict(code=code,name=x['name'],receipt=x['receipt'],target=x['target'],net=net,
                        dart_check='BALANCED',method=p['method'],multiple_tables=False,table=p['table'],kind=p['kind'],
                        roots=p['roots'],bridges=p['bridges'],links=p['links']))
    for row in out:row['review_flags']=sorted(set(flags[row['code']]))
    target=DEST/'filing_first';target.mkdir(exist_ok=True)
    (target/'filings.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
    (DEST/'classified.json').write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
    # Reuse only the public filing text for the same aliases as the previous benchmark.
    ff.DEST=target
    ff.OUT=D.parent/'tree50_repeat01'
    ff.publish(out)
    with closing(sqlite3.connect(target/'review.sqlite')) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS candidates(receipt TEXT, plan INTEGER, table_no INTEGER, kind TEXT, payload TEXT, PRIMARY KEY(receipt,plan))')
        db.execute('DELETE FROM candidates')
        for x in data:
            db.executemany('insert into candidates values(?,?,?,?,?)',[(x['receipt'],j,p['table'],p['kind'],dump(p)) for j,p in enumerate(x['plans'],1)])
    import verified_basis
    verified_basis.run()
    print(tokens,cost,[(k,v) for k,v in flags.items() if v])
    print('counts',sum(x['examined'] for x in data),sum(len(x['plans']) for x in data),sum(len(p['links']) for x in data for p in x['plans']))
if __name__=='__main__':run()

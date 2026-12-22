"""Combine only sealed DART outputs, before opening any reference files."""
from detail_pilot import *
from freeze_display33 import projections, PILOT, REST
import selection_trial50 as trial
sys.addaudithook(trial.guard)
PREVIOUS='2c4817e7e7b72d07b297181a285be6f9117124db5f2132e4040d8e6d1fed03f8'
CURRENT='60facc692f8b7b99af443b322136497c9bfbf910c774bc4941b9191fb69c5a67'
dest=OUT/'groups5_202609/live'
def read(f):return pinned(f,f.stem.split('-')[-1])
run=pinned(dest/f'frozen-{CURRENT}.json',CURRENT)
stage=read(dest/run['stage1'])
packets=read(dest/stage['packets'])
previous=pinned(OUT/'detail_pilot'/f'display33-{PREVIOUS}.json',PREVIOUS)['data']
ids=set()
def usage(calls):
    u=dict(inputs=0,outputs=0,usd=0,calls=len(calls))
    for c in calls:
        assert c['id'] not in ids
        ids.add(c['id'])
        a=c['usage']
        k=a['input_tokens_details']
        w=k['cache_write_tokens_details']
        cached=k['cached_tokens']
        assert w['ttl_30m_tokens']+w['ttl_12h_tokens']==k['cache_write_tokens']
        u['inputs']+=a['input_tokens']
        u['outputs']+=a['output_tokens']
        u['usd']+=((a['input_tokens']-cached-k['cache_write_tokens'])*.10+cached*.01+w['ttl_30m_tokens']*.125+w['ttl_12h_tokens']*.25+a['output_tokens']*.50)/1e6
    return u

def evidence(row,logs):
    for det in row['details']:
        matches=[a for a in logs if a['prompt']==3 and a['input']['parent']==det['parent']]
        if matches:
            call,=matches
            proposal=json.loads(call['output'])
            det['proposed']=proposal['table']
            det['requested']=proposal['items']
            det['candidates']=[dict(id=t['table'],context=t['heading'],unit=t['unit']) for t in call['input']['candidates']]

oldlogs={}
for h in [PILOT,REST]:
    f,=(OUT/'detail_pilot').glob('plan-*/*/frozen-'+h+'.json')
    for rec in read(f)['results']:
        oldlogs[rec['code']]=[read(f.parent.parent/fn) for fn in rec['calls']]
levels=read(OUT/'level33'/('inputs-'+KEY)/('levels-'+RUN+'.json'))['results']
for x,(r,p),lev in zip(previous,frozen_pairs(),levels,strict=True):
    assert x['code']==r['code']==lev['code']
    logs=oldlogs.get(x['code'],[])
    x.update(new=False,usage=usage(r['calls']+[lev]+logs),num=r['count'])
    evidence(x,logs)
assert len(ids)==168
data=[]
for r,p,x in zip(stage['results'],packets,run['results'],strict=True):
    assert x['code']==r['code'] and x['filing_sha']==p['sha'] and 'error' not in x
    assert not x['trace'] and r['state']['verified'] and not r['state']['reselect_count']
    public,private=prepare(p)
    tid,raw,items=private[r['number']]
    assert (tid,raw)==(r['table'],r['raw'])
    logs=[read(dest/fn) for fn in x['calls']]
    evidence(x,logs)
    u=usage(r['calls']+logs)
    details=x['details']
    parts=[]
    tables=filing(r)
    t=tables[int(tid[1:])]
    g=Grid(t)
    unit=t.unit
    if details:
        assert sum(v['krw'] for v in x['parents'])==r['total']+x['gap']
        assert abs(x['gap'])*2<=(len(x['parents'])+1)*SCALES[unit]
        note='사업부 합계 검산 · 하위 금액은 부모에 포함'
        for v in x['parents']:
            assert amount(t,v['value'])==v['krw'] and t.cells[v['label']]==v['name']
            name=v['name']
            y,col=pos(v['label'])
            if col>1 and '회사' in g.val(g.at(1,1)) and g.val(g.at(y,1)):
                name=t.cells[g.at(y,1)]+' / '+name
            d=next((a for a in details if a['parent']==v),{})
            parts.append([name,v['krw'],v['value'],d.get('status','조정' if v['adjustment'] else '비양수'),'parent'])
            for c in d.get('children',[]):
                z=tables[int(c['table'][1:])]
                Grid(z)
                assert amount(z,c['value'])==c['krw'] and z.cells[c['label']]==c['name']
                parts.append([c['name'],c['krw'],c['table']+' '+c['value'],'','child'])
            if d.get('status')=='부분':
                parts.append(['미세분화 잔액',d['unallocated'],'차액','','balance'])
    else:
        projection,unit,note=projections(raw,items,r['total'])
        # Retain the complete column, separating gross, eliminations and net.
        for name,a,key,_,_ in projection:
            kind=name.split(' / ')[-1]
            status={'단순합계':'조정 전','내부거래제거':'차감','합계':'조정 후'}.get(kind,'')
            parts.append([name,a,key,status,'parent' if status=='조정 후' else ''])
        net=[a for _,a,_,k,_ in parts if k=='조정 후']
        x['gap']=sum(net)-r['total']
        assert net and abs(x['gap'])*2 <= SCALES[unit]*(len(net)+1)
        note='조정 후 합계만 검산 · 제품별 금액은 내부거래 제거 전'
    found=sum(bool(d['children']) for d in details)
    result=f'하위 매출 {found}/{len(details)}부문' if details else '기존 표 유지'
    data.append(dict(company=r['company'],code=r['code'],receipt=r['receipt'],scope=r['scope'],total=r['total'],
        sha=r['filing_sha'],initial=tid,tid=tid,raw=raw,original=raw,level=x['level'],trace=x['trace'],
        mode='사업부 탐색' if details else '그대로 사용',result=result,parts=parts,note=note,unit=unit,
        details=details,found=found,stages=[c['prompt'] for c in logs[1:]],calls=len(logs)-1,first_calls=len(r['calls']),
        new=True,usage=u,num=r['count'],gap=x['gap'],scanned=x.get('scanned',0)))
    print(r['company'],u,x['gap'],len(parts))
assert len({x['code'] for x in data+previous})==38
print('new',len(ids)-168,run['elapsed'],{k:sum(x['usage'][k] for x in data) for k in u})
print(save(dest,'display38',dict(sources=[PREVIOUS,CURRENT],data=data+previous)))

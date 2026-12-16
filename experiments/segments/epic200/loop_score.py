"""Offline paired analysis. Prior rows only used after freezing both arms."""
from loop_agent import sample,file,load,save,assess,Filing,RUN
from summarize import estimate
from collections import Counter
from statistics import median
import csv,sqlite3
from contextlib import closing

def old(name):
    with (RUN.parent/'tool50'/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def stats(log):
    return dict(calls=len(log),input_tokens=sum(r['usage']['input_tokens'] for r in log),output_tokens=sum(r['usage']['output_tokens'] for r in log),
                usd_estimate=float(sum(estimate(r['usage']) for r in log)),median_call_seconds=median(r['seconds'] for r in log))
def score():
    previous={r['code']:r for r in old('coverage')}
    prevrows=old('revenue_rows')
    res=[];facts=[];research=[];reviews=[];selective=[];issues=[];audited=[]
    for d in sample():
        code=d['code'];p=previous[code];assert p['receipt']==d['receipt']
        doc=Filing(code)
        first=load(file(code,1));r=[first]
        if file(code,2).exists():r.append(load(file(code,2)))
        frozen=load(file(code,'freeze'));rv=load(file(code,3));final=load(file(code,'final'))
        v=frozen['result'];w=final['result']
        assert doc.target==int(p['total_krw'])
        doc.initial()
        doc.fetch(first['answer']['requests'])
        assert assess(doc,r[-1])==v
        if final['action']=='replace':assert assess(doc,rv)==w
        if not v['valid']:selective.append(rv)
        research.extend(r);reviews.append(rv)
        same=(v['kind'],v['facts'])==(w['kind'],w['facts'])
        if v['valid']:assert same,'selective review would change this benchmark'
        before=sorted((x['label'],int(x['krw'])) for x in prevrows if x['code']==code)
        after=sorted((x['name'],x['krw']) for x in w['facts'])
        flag=''
        if p['final_kind']=='segment' and w['kind']!='segment':flag='기존 사업부 누락'
        elif w['kind']=='segment' and p['final_kind']!='segment':flag='신규 사업부 분류 검토'
        elif w['kind']=='segment' and before!=after:flag='금액 또는 명칭 변경'
        if flag:issues.append((d['name'],flag))
        if not flag and w['kind']=='segment':audited.append(d['name'])
        res.append([code,d['name'],d['receipt'],p['final_kind'],v['kind'],w['kind'],v['valid'],final['action'],not same,
                    len(r),len(first['answer']['requests']),str(frozen['opened']),doc.target,flag,v['reason'],rv['answer']['reason'],
                    float(sum(estimate(item['usage']) for item in r)),float(estimate(rv['usage'])),sum(item['seconds'] for item in r),rv['seconds']])
        for stage,a in [('research',v),('reviewed',w)]:
            for z in a['facts']:
                facts.append([code,d['name'],d['receipt'],stage,a['kind'],z['name'],z['krw'],','.join(z['cells']),z['adj'],flag])
    assert len(res)==len(reviews)==50 and len(research)<=100
    assert len(list(RUN.glob('*.started')))==len(research+reviews)
    with closing(sqlite3.connect(RUN/'comparison.sqlite')) as db,db:
        for name,cols,data in [('comparison','code,company,receipt,v1,research,reviewed,valid_first_arm,review_action,changed,research_calls,tool_requests,opened_tables,total_krw,flag,research_reason,review_reason,research_est_usd,review_est_usd,research_seconds,review_seconds',res),
                               ('facts','code,company,receipt,stage,kind,label,krw,cells,adjustment,flag',facts),
                               ('common_segments','code,company,receipt,stage,kind,label,krw,cells,adjustment,flag',[z for z in facts if z[3]=='reviewed' and z[4]=='segment' and not z[8] and not z[9]])]:
            with (RUN/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(cols.split(','));w.writerows(data)
            db.execute(f'DROP TABLE IF EXISTS {name}')
            db.execute(f'CREATE TABLE {name}({cols})')
            db.executemany(f"INSERT INTO {name} VALUES({','.join('?' for _ in cols.split(','))})",data)
    out=dict(research=stats(research),review=stats(reviews),all=stats(research+reviews),failed_only_replay=stats(research+selective),
             common_segments=len(audited),flags=issues,changes=sum(r[8] for r in res),research_kinds=Counter(r[4] for r in res),reviewed_kinds=Counter(r[5] for r in res),
             review_actions=Counter(r[7] for r in res),tool_issuers=sum(bool(r[10]) for r in res),
             median_research_seconds=median(r[-2] for r in res),median_both_seconds=median(r[-1]+r[-2] for r in res))
    print(out);save(RUN/'summary.json',out)
if __name__=='__main__':score()

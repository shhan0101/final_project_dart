"""Audit a frozen DART run without LLM calls or reference data."""
import csv,io,sys
import selection_trial50 as trial
sys.addaudithook(trial.guard)
from detail_pilot import denominator,combined_other,filing,amount,SCALES
from detail_limits import too_much_missing
from stage3 import eligible
from pipeline_paths import *
from collections import Counter
from disclosed_usage import usage
import json,hashlib
d=PIPELINE33/'flow23_v4_01'
def read(p):
 b=p.read_bytes()
 assert hashlib.sha256(b).hexdigest()==p.stem.split('-')[-1],p
 return json.loads(b)

def one(path,pattern):
    p,=path.glob(pattern)
    return read(p)

def write(name,rows):
    buf=io.StringIO(newline='')
    csv.writer(buf).writerows(rows)
    raw=buf.getvalue().encode('utf-8-sig')
    path=d/(name+'-'+hashlib.sha256(raw).hexdigest()+'.csv')
    if not path.exists():path.write_bytes(raw)
    print(path.name)

if __name__=='__main__':
    cfg=one(d,'cohort-*.json')
    assert cfg['retry_other_percent']==cfg['parent_only_percent']==30
    reviewed={r['code']:r for r in one(d,'reviewed-*.json')['results']}
    packets={p['revenue']['code']:p['revenue'] for p in one(d,'packets-*.json')}
    xs=one(d,'config-*/frozen-*.json')['results']
    assert len(xs)==len(reviewed)==len(packets)==23
    companies=['종목코드 기업 경로 선택상태 원표재선택수 최초분류 최종분류 표 전사원 합산원 차이원 허용한도원 검산 세부대상 재탐색 재탐색후채택 세부채택 기타기준유지 3차처리 비중합 세부반영사업부 법인추정사업부 1차호출 2차호출 3차호출 추정USD 오류 접수번호'.split()]
    segments=['종목코드 기업 사업부 사업부원 최초상태 최초기타합산율 재탐색상태 재탐색기타합산율 최종상태 30프로유지 채택항목 실제비중반영셀 최초오류 재탐색오류'.split()]
    totals=Counter()
    seen=set()
    for x in xs:
        c=x['code'];r=reviewed[c];packet=packets[c];tabs=filing(x)
        assert x['total']==packet['total'] and x['receipt']==packet['receipt']
        def cell(tid,ref):
            t=tabs[int(tid[1:])]
            assert t.grid and t.id==tid
            return amount(t,ref)
        ps=x['parents']; ds=x['details']
        direct=proxy=0;weight='';used=set();excluded=set()
        files=list((d/'composition'/c).glob('frozen-*.json'))
        rec=list((d/'recovery3'/c).glob('result-*.json'))
        third='대상 외'
        gap=limit=None
        if x.get('product_checked'):
            rows,unit,_=x['projection']
            keys=[k.strip() for row in rows for k in row[2].split(',')]
            assert len(keys)==len(set(keys))
            for row in rows:
                assert sum(cell(x['final_table'],k.strip()) for k in row[2].split(','))==row[1]
            gap=sum(a[1] for a in rows)-x['total']
            assert gap==x['product_gap']
            limit=(1+len(keys))*SCALES[unit]/2
        elif x['level']=='SEGMENT' and ps and x['checked']:
            refs=[];scales=[]
            for p in ps:
                src=p.get('sources') or [dict(table=p['table'],cell=p['value'],sign=1,scale=SCALES[p['unit']])]
                assert sum(cell(s['table'],s['cell'])*s['sign'] for s in src)==p['krw']
                refs.extend((s['table'],s['cell']) for s in src)
                scales.extend(s['scale'] for s in src)
            assert len(refs)==len(set(refs))
            gap=sum(p['krw'] for p in ps)-x['total']
            assert gap==x['gap']
            limit=(sum(scales)+(packet['precision'] if r['route']=='stage2' and not x['trace'] else SCALES[ps[0]['unit']]))/2
        if files:
            assert not rec and len(files)==1
            z=read(files[0]);third='통합'
            assert z['source'] in [f.name for f in d.glob('config-*/'+c+'-*.json')]
            gap=sum(g['final'] for g in z['groups'])+z['elimination']-x['total']
            assert gap==z['gap']
            limit=(1+sum(g['bridge']['unit_won'] for g in z['groups']))/2 if z['basis']=='순매출' else (1+sum(SCALES[p['unit']] for p in ps))/2
            mix=z['composition']['groups']
            weight=sum(a['weight'] for g in mix for a in g['parts'])
            assert abs(weight-1)<1e-10
            for g in mix:
                p=ps[int(g['segment'][1:])-1]
                if g['basis']=='subsidiary':proxy+=1
                elif g['basis']!='none':
                    direct+=1
                    used.update(a['ref'] for a in g['parts'] if a['ref'] and a['weight']>0)
                if g['basis']=='none':excluded.add((p['table'],p['value']))
        elif rec:
            z=read(rec[0]);third=z['status']
            if 'parts' in z:
                gap=sum(p['krw'] for p in z['parts'])-x['total']
                limit=(1+sum(SCALES[p['unit']] for p in z['parts']))/2
            else:gap=limit=None
        elif eligible(x):third='통합 근거 없음'
        retry=adopt=kept=held=0
        for v in ds:
            a=v['attempts'];p=v['parent'];first=a[0]
            def ratio(item):
                return round(combined_other(item)/denominator(item),6) if item['children'] else ''
            expected=bool(first['hits'] and (first['status'] not in ('부분','일치') or too_much_missing(combined_other(first),denominator(first))))
            assert (len(a)==2 or bool(first.get('retry_error')))==expected
            retry+=len(a)==2
            kept+=bool(v['children']);adopt+=bool(v['children'] and len(a)==2)
            held+=bool(v.get('parent_only'))
            if v.get('parent_only') and files:assert (p['table'],p['value']) in excluded
            if v['children']:assert not too_much_missing(combined_other(v),denominator(v))
            hit=[]
            for i in v['children']:
                assert cell(i['table'],i['value'])==i['krw']
                ref=i['table']+':'+i['value']
                if ref in used:hit.append(ref)
            segments.append([c,x['company'],p['name'],p['krw'],first['status'],ratio(first),a[1]['status'] if len(a)>1 else '',ratio(a[1]) if len(a)>1 else '',v['status'],int(bool(v.get('parent_only'))),' | '.join(i['name'] for i in v['children']),','.join(hit),first.get('error',''),a[1].get('error','') if len(a)>1 else first.get('retry_error','')])
        calls=[*list((d/'composition'/c).glob('decision-*.json')),*list((d/'recovery3'/c).glob('decision-*.json'))]
        counts=[];cost=0
        for idx,items in enumerate([x['first_calls'],x['calls'],[dict(file=f.name,usage=read(f)['usage']) for f in calls]],1):
            count=0
            for item in items:
                key=item['file'] if idx>1 else item['key']
                if key in seen:continue
                seen.add(key);u=usage(item['usage']);totals.update(u);count+=1;cost+=u['cost']
            counts.append(count)
        ok=gap is not None and abs(gap)<=limit
        companies.append([c,x['company'],x['route'],r['status'],r['state'].get('reselect_count',0),x['initial'],x['level'],x['final_table'],x['total'],x['total']+gap if gap is not None else '',gap,limit,'통과' if ok else '검토',len(ds),retry,adopt,kept,held,third,weight,direct,proxy,*counts,round(cost/1e9,8),str(x['errors']),x['receipt']])
        print(x['company'],x['level'],gap,ok,len(ds),retry,adopt,kept,held,third,direct,proxy,x['errors'])
    print(totals)
    write('companies',companies)
    write('segments',segments)

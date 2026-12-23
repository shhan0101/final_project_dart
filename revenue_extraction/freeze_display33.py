"""Freeze display data before the separate reference comparison."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    sys.addaudithook(trial.guard)
from detail_pilot import OUT, KEY, RUN, original_bytes, frozen_pairs, pinned, save, Table, Grid, SCALES, flat, re, clean
from table_only_preview import prepare_bytes
from collections import Counter

PILOT='e1f2bb67a5c559e8fafea22d47f370ea06e6e333555e66ec52306a3913827e90'
REST='0b953b60d616bf4686e738a28ec8d84a2ac268b13bffd19d7b90e68c69476cf9'

def projections(raw,items,total):
    if 'rows' in items[0]:
        order=sorted(items,key=lambda i:not re.search('품목|제품명|서비스명',i['method']))
        opt=order[0]
        groups={}
        for row in opt['rows']:
            name=row['name']
            labels=list(dict.fromkeys(a['name'] for it in items if it['method']=='상위 부문'
                for a in it['rows'] if a['cell']==row['cell'] and a['name']!=name))
            full=' / '.join([k for k in labels if flat(k) not in ('제품','상품','기타','제품/상품','용역 등')]+[name])
            v=groups.setdefault(full,[0,[]])
            v[0]+=row['won']
            v[1].append(row['cell'])
        assert sum(v[0] for v in groups.values())==total+opt['gap_won']
        return [[k,a,', '.join(c),'',''] for k,(a,c) in groups.items()],opt['unit'],'검산된 후보의 '+(opt['method'] or '항목')+' 기준 · 동일 항목 합산'
    from random30_summary import amount
    unit,=items[0]['units']
    g=Grid(Table(0,raw,'','',''))
    end,col=[(y,x) for y in g.rows for x in g.cols if
       (v:=amount(g.val(g.at(y,x)),unit)) is not None and abs(v-total)*2<=SCALES[unit]][-1]
    out=[]
    for y in range(1,end):
        key=g.at(y,col)
        val=amount(g.val(key),unit)
        if val is None:continue
        labels=[g.t.cells[k] for k in g.left(y,col) if len(g.val(k))<65 and not re.search(r'\d+\(\$',g.val(k))]
        if not labels or flat(labels[0]) in ('합계','총계'): continue
        out.append([' / '.join(labels),val,key,'',''])
    subs=[v for v in out if flat(v[0]).endswith('소계')]
    if subs:out=subs
    return out,unit,'누적 열 원문 투영 · 소계 포함 가능, 행 합산 금지'

def main():
    cases={}
    ids=set()
    for h in (PILOT,REST):
        f,=(OUT/'detail_pilot').glob('plan-*/*/frozen-'+h+'.json')
        for r in pinned(f,h)['results']:
            assert r['code'] not in cases
            stages=[]
            for fn in r['calls']:
                path=f.parent.parent/fn
                rec=pinned(path,path.stem.split('-')[-1])
                assert rec['id'] not in ids and rec['status']=='completed'
                ids.add(rec['id'])
                stages.append(rec['prompt'])
            r['stages']=stages
            cases[r['code']]=r
    levels=pinned(OUT/'level33'/('inputs-'+KEY)/('levels-'+RUN+'.json'),RUN)['results']
    data=[]
    for (r,p),l in zip(frozen_pairs(),levels,strict=True):
        code=r['code']
        x=cases.get(code,{})
        assert code==l['code'] and r['table']==l['table'] and r['filing_sha']==l['sha']
        assert [c['stage'] for c in r['calls']]==['select','check']
        if x:assert x['initial_level']==l['level'] and x['filing_sha']==l['sha']
        xml=original_bytes(r)
        _,v=prepare_bytes(p,xml)
        trace=x.get('trace',[])
        tid,raw,items=v[trace[-1]['number'] if trace else r['number']]
        assert raw==x.get('raw',r['raw'])
        stages=x.get('stages',[])
        assert stages.count(0)==stages.count(1)==len(trace)
        children=x.get('details',[])
        if l['level']=='SEGMENT':
            assert len(children)==stages.count(3) and stages.count(2)==1
            parts=[]
            unit=x['parents'][0]['unit']
            note='사업부 합계 검산 · 하위 금액은 부모에 포함'
            for parent in x['parents']:
                child=next((z for z in children if z['parent']==parent),{})
                status=child.get('status','조정' if parent['adjustment'] else '비양수')
                parts.append([parent['name'],parent['krw'],parent['value'],status,'parent'])
                groups={}
                for c in child.get('children',[]):
                    a=groups.setdefault(c['name'],[0,[]])
                    a[0]+=c['krw']
                    a[1].append(c['table']+' '+c['value'])
                for name,(a,keys) in groups.items():
                    parts.append([name,a,', '.join(keys),'','child'])
                if status=='부분':
                    parts.append(['미세분화 잔액',child['unallocated'],'차액','','balance'])
            assert sum(v[1] for v in parts if v[4]=='parent')==r['total']+x['gap']
        else:
            parts,unit,note=projections(raw,items,r['total'])
        assert parts
        mode='표 재선택' if trace else '사업부 탐색' if children else '그대로 사용'
        found=sum(bool(c['children']) for c in children)
        result=(f'하위 매출 {found}/{len(children)}부문' if children else
                '2회 종료 · OTHER' if trace and trace[-1]['level']=='OTHER' else
                '표 변경' if tid!=r['table'] else '기존 표 유지')
        data.append(dict(company=r['company'],code=code,receipt=r['receipt'],scope=r['scope'],total=r['total'],
            sha=l['sha'],initial=r['table'],tid=tid,raw=raw,original=r['raw'],level=l['level'],trace=trace,
            mode=mode,result=result,parts=parts,note=note,unit=unit,details=children,found=found,
            stages=stages,calls=len(stages),first_calls=len(r['calls'])))
        print(r['company'],len(parts),mode,result,parts[0][0][:30])
    assert len(data)==len(set(v['code'] for v in data))==33
    print(len(ids),Counter(v['mode'] for v in data))
    print(save(OUT/'detail_pilot','display33',dict(sources=[RUN,PILOT,REST],data=data)))

if __name__=='__main__':main()

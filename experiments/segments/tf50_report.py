from tf50_retry import *
from tf50_graph import require_receipt
import html
from html import escape as esc
def money(v):return f'{v/1e8:,.6f}' if 0<v<500000 else f'{v/1e8:,.2f}'
def pct(x,y):return ('0.01% 미만' if 0<x/y<0.0001 else f'{100*x/y:.2f}%') if y else '—'
def tags(ts):return ' · '.join(names[k] for k in ts)
def write(name,h,body):
    with (base/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(h.split());w.writerows(body)
def review(c,i):
    raw=read(base/(c+'_2.json'))['answer']
    z=next(a for a in raw.get('items',raw.get('parents',[])) if a['id']==i)
    if c in reviews and c!='100090':
        z=next(a for a in read(base/(c+'_3.json'))['items'] if a['id']==i)
    return z
def evaluate(c,i,n,x,tables,used):
    original=x['tags'];v=n['won'];note=x['why'];parts=[]
    if not needs_search(x):return '단일',[(n['name'],original[0],v,','.join(n['refs']))],note,None
    z=review(c,i)
    note=z['why']
    if z.get('single'):
        return '단일 재확인',[(n['name'],z['single'],v,','.join(n['refs']))],note,None
    source=z.get('parts',[])
    if c=='100090':
        # T38 R7 is the wind subtotal, not plant. Use each disjoint product subtotal once.
        source=[('T38:R4C4','조선',20),('T38:R7C4','해상풍력',17),('T38:R13C4','특수선',21),('T38:R16C4','수리개조',20),('T38:R22C4','기타',30)]
    for ref,label,t in source:
        k,cell=ref.split(':')
        a=amount(tables[k],cell)
        if label=='기타':t=30
        if ref=='T11:R10C5' and c=='003550':t=30
        if c=='460850' and '스크랩' in label:t=30
        if c=='460850' and ref=='T7:R7C5':t=0
        assert 0<=t<=30 and a>=0 and ref not in used,(c,i,ref)
        used.add(ref);parts.append((label,t,a,ref))
    if not parts or not any(t for l,t,a,k in parts):
        return '미분리',[(n['name'],0,v,','.join(n['refs']))],note,None
    subtotal=sum(a for _,_,a,k in parts)
    gap=v-subtotal
    same=set(n['refs'])=={k for _,_,_,k in parts}
    if c=='100090':
        return '추정 별도',[(n['name'],0,v,','.join(n['refs']))],'T38 품목 합계 449,689백만원과 외부매출 449,016.595백만원의 차이. 범위가 불확실해 기본 집계에서 제외하고 비율 적용 예시만 별도 제시.',(subtotal,parts)
    assert abs(gap)*100<5*v and gap>=0 and (same or z['scope']=='full'),(c,gap,same,z)
    if gap:parts.append(('반올림 차이',0,gap,''))
    if same:note='상위 매출을 구성하는 동일 원표 행을 사용. 별도 검산 실적에서 제외.'
    if c=='460850':note+=' 자동차 부품과 배터리용 부품이 함께 있는 행 및 용도 불명 매출은 미분류.'
    if c=='214420':note='T29 품목 합계가 상위보다 298,000원 작아 차액을 미분류로 보존.'
    if c=='282330':note='T50 택배·광고·기타 매출. 기타는 30번으로 유지.'
    if len({t for l,t,a,k in parts if t})<2:
        return '기타만 구분',parts,'기타 7.2억원만 분리. 반도체용 특수가스·전지소재·냉매의 개별 금액은 확인되지 않음.',(subtotal,parts)
    return ('원표 배분' if same else '다른 표 배분'),parts,note,(subtotal,parts)
def main():
    company=[];detail=[];ledger=[];stats=Counter();cards=[];overview=[];counts=Counter()
    for c in codes:
        nm=U[c]['name']
        if not parents(c):
            company.append([nm,c,'동일 기간 자료 없음',0,0,0,0,'','','','','','',''])
            continue
        ns=primary(c);items=require_receipt(c);raw=read(base/(c+'_1.json'))['items']
        tables=index(dict(code=c))['tables'] if targets(c) else {}
        count=Counter();hits=Counter();used=set();blocks=[];assigned=Counter()
        extra=[r for r in rows if r[0]==c and int(r[7])>0 and '기타' in r[6] and r[4] in {n['table'] for n in ns}]
        for i,(n,x) in enumerate(zip(ns,items,strict=True)):
            state,parts,why,check=evaluate(c,i,n,x,tables,used)
            stats[state]+=1
            if len(raw[i]['tags'])>1:stats['raw_multi']+=1
            if not any(raw[i]['tags']):stats['raw_unknown']+=1
            if x.get('manual'):stats['audit']+=1
            if needs_search(x):hits['multi']+=1
            hits[state]+=1
            label=n['name'] if c!='083420' else x['label']
            if len(label)>50:label=x['label']
            v=n['won'];assert sum(a for _,_,a,_ in parts)==v
            allocation=Counter()
            for l,t,a,k in parts:
                count[t]+=a;allocation[t]+=a
                ledger.append([nm,c,i+1,label,l,names[t],a,k,n['basis'],state])
            for t in allocation:assigned[t]+=1
            selected=' / '.join(names[t]+' '+money(a)+'억' for t,a in allocation.most_common())
            diff=(check[0]-v)/v if check else None
            detail.append([nm,c,i+1,label,n['basis'],v,tags(raw[i]['tags']),tags(x['tags']),state,selected,allocation[0],n['table'],','.join(n['refs']),x['source'],why,check[0] if check else '',f'{diff:.6%}' if check else '',U[c]['q3'],x.get('manual',False)])
            if needs_search(x):overview.append([nm,label,state,selected])
            if x.get('manual'):why='초안 검토 · '+why
            text=''.join(f'<li>{esc(l)} · {names[t]} <b>{money(a)}</b> <small>{esc(k)}</small></li>' for l,t,a,k in parts)
            if state=='추정 별도':
                text+='<li>참고용 비례 추정 · 기본 합계 제외</li>'+''.join(f'<li>{l} · {names[t]} <b>{money(v*a/check[0])}</b> <small>{k}</small></li>' for l,t,a,k in check[1])
            blocks.append(f'<section><b>{esc(label)}　{money(v)}억</b>　<small>{state}　{esc(n["table"])}</small><p>{esc(selected)}</p><details><summary>판단 근거와 원표 셀</summary>후보　{tags(x["tags"])}<br>원표　{esc(", ".join(n["refs"]))}<br>{esc(why)}<ul>{text}</ul></details></section>')
        for r in extra:
            count[30]+=int(r[7]);ledger.append([nm,c,'기타',r[6],r[6],names[30],int(r[7]),r[11],r[2],'기타 유지'])
            blocks.append(f'<section>기타 유지　{money(int(r[7]))}억　<small>{esc(r[11])}</small></section>')
        total=sum(count.values());target=read(W/'output'/(c+'.json'))['statement'].get('TQA')
        assert total==sum(n['won'] for n in ns)+sum(int(r[7]) for r in extra)
        assert set(count)<=set(range(31))
        basis=ns[0]['basis']
        comp=' · '.join(f'{names[t]} {pct(a,total)}' for t,a in count.most_common() if a)
        company.append([nm,c,basis,len(ns),hits['단일'],hits['multi'],hits['원표 배분']+hits['다른 표 배분'],total,target,count[0],count[30],pct(total-count[0],total),pct(total-count[0]-count[30],total),comp])
        counts['extra']+=len(extra);counts['unresolved']+=bool(count[0]);counts['multi']+=bool(hits['multi']);counts['split']+=bool(hits['원표 배분']+hits['다른 표 배분'])
        if targets(c):print(nm,hits['multi'],comp)
        code=U[c]['q3']
        cards.append((count[0]/total,nm,f'<details class="card" data-m="{int(bool(hits["multi"]))}" data-u="{int(bool(count[0]))}"><summary><b>{nm}</b> <small>{c}　{basis}　{len(ns)}개 항목</small><p>{comp}</p></summary><p>비중 분모 {money(total)}억　손익계산서 누적 {money(target) if target else "미확보"}억　<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={code}">DART 원문 ↗</a></p>{"".join(blocks)}</details>'))
    print(stats,counts)
    assert len(company)==50 and len(detail)==121
    write('companies.csv','기업 코드 기준 상위항목 단일후보 복수검토 금액분리 상위합원 손익누적원 미분류원 기타원 기타포함분류율 기타제외분류율 테마별비중',company)
    write('segments.csv','기업 코드 번호 항목 기준 매출원 Luna초안 검토후후보 처리 결과 미분류원 상위표 상위셀 분류근거위치 설명 검산합원 검산차이 접수번호 수동검토',detail)
    write('allocation.csv','기업 코드 번호 항목 하위내용 테마 금액원 근거셀 기준 처리',ledger)
    write('multi.csv','기업 항목 처리 금액배분',overview)
    for r in company:
        if not r[3]:cards.append((-1,r[0],f'<details class="card" data-u="0" data-m="0"><summary>{r[0]}　<small>{r[1]}　동일 기간 자료 없음</small></summary></details>'))
    save(base/'web.json',dict(cards=sorted(cards,reverse=True),overview=overview,stats=stats,counts=counts))
if __name__=='__main__':main()

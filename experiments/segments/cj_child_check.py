"""Offline comparison only. CJ reference coordinates are never part of extraction or prompts."""
from cj_child_pilot import *
import csv,html
def norm(s):return re.sub('(사업부문|사업)$','',flat(s))
def audit_items(f,p,items):
    checks=[]
    for x in items:
        table,key=x['ref'].split('|')[0].split(':')
        t=f.tables[table];_=t.grid
        section=f.sections[t.section][0]
        why='귀속 근거 미확정'
        ids=x['p']
        if '생산설비' in section or '연간사업계획' in flat(t.post):
            why='생산능력·계획 표 제외'
        elif re.search('별도|개별재무',flat(t.post.split('다.')[0][:75])):
            why='별도 기준 제외'
        elif '상품군별' in t.pre and '사업부문' not in flat(t.text[:110]):
            why='상품군과 사업부 귀속 미확정'
        else:
            y,j=map(int,re.findall(r'\d+',key))
            headings=[]
            for k,label in t.cells.items():
                a,b=map(int,re.findall(r'\d+',k))
                if a<y and b<=j<b+int(t.meta[k].get('COLSPAN',1)):headings.append(norm(label))
            m=[i for i,r in enumerate(p['parts']) if norm(r['name']) in headings]
            if len(m)==1:ids=m;why='누적 열 부문명 확인'
        checks.append(dict(**x,verified_parents=ids,decision=why))
    return checks
def bridge(f):
    # Only support matching segment axes, a fully reconciled revenue bridge and one other source.
    tabs=[t for t in f.tables.values() if t.section.startswith('N') and 'CFY2026dTQA' in t.ctx]
    def select(*keys):
        return next((t for t in tabs if all(k in flat(t.text) for k in keys)),None)
    net=select('순매출액','부문합계','누적')
    split=select('재화의판매','용역의제공','부문합계','누적')
    total=select('기타원천으로부터의수익','임대수익','총수익','누적')
    if not all([net,split,total]):return []
    def amount(t,label,col):
        _=t.grid
        k,=[k for k,v in t.cells.items() if k.endswith('C1') and label in flat(v)]
        key=k.split('C')[0]+'C'+str(col)
        assert t.meta[key]['ACONTEXT'].startswith('CFY2026dTQA')
        return cell(t,key)
    result=[]
    for t in net,split,total:_=t.grid
    for k,v in net.cells.items():
        if flat(v)!='누적':continue
        y,j=map(int,re.findall(r'\d+',k))
        head=f'R{y-1}C{j-1}'
        if head not in net.cells:continue
        assert net.cells[head]==split.cells[head] and split.cells[k]=='누적'
        a=amount(net,'순매출액',j);b=amount(split,'재화의판매',j);d=amount(split,'용역의제공',j)
        assert b+d==amount(split,'합계',j) and a>=b+d
        result.append([net.cells[head],a,b,d,a-b-d])
    assert sum(r[1] for r in result)==amount(total,'총수익',3)
    assert sum(r[4] for r in result)==amount(total,'임대수익',3)
    return result
def compare():
    _,parent=load('001040')
    # Separate reference annotations for the five-company audit.
    refs=[(128,[(i,1,i,4) for i in range(2,6)]),(213,[(1,i,4,i) for i in range(2,6)]),
          (34,[(i,1,i,8) for i in range(3,7)]),(20,[(i,1,i,2) for i in range(2,5)]),(135,[(i,1,i,4) for i in range(2,5)])]
    records=[];summary=[];audit=[];extra=[];usage=[]
    for c,(n,axis) in zip(sample,refs):
        p=read(dest/f'{c}_parent.json')
        f=load(c)[1] if p['independent'] else parent
        assert p['sha']==f.sha
        tab=parent.tables['T'+str(n)];_=tab.grid
        lookup={norm(tab.cells[f'R{i}C{j}']):(cell(tab,f'R{y}C{x}'),f'R{y}C{x}') for i,j,y,x in axis}
        assert len(lookup)==len(p['parts'])==len(axis)
        name=p['company'];subtotal=sum(x['krw'] for x in p['parts'])
        for r in p['parts']:
            v,k=lookup[norm(r['name'])]
            records.append([name,r['name'],p['table']+':'+','.join(r['refs']),r['krw'],tab.id+':'+k,v,r['krw']-v,'동일' if v==r['krw'] else '표시단위 내' if abs(r['krw']-v)<SCALES[tab.unit] else '검토'])
        summary.append([name,p['basis'],len(p['parts']),subtotal,p['target'],subtotal-p['target'],tab.id,sum(v for v,k in lookup.values())])
        items=read(dest/f'{c}_items.json') if (dest/f'{c}_items.json').exists() else []
        checks=audit_items(f,p,items)
        for x in checks:audit.append([name,x['label'],x['ref'],x['raw'],','.join(p['parts'][i]['name'] for i in x['verified_parents']),x['decision']])
        br=bridge(f) if any(x['decision']=='누적 열 부문명 확인' for x in checks) else []
        if br:
            assert {norm(r[0]) for r in br}=={norm(r['name']) for r in p['parts']}
            assert abs(sum(r[1] for r in br)-p['target'])<=500
            extra+=br
        save(dest/f'{c}_checked.json',dict(source=p,review=checks,derived=br,group_external_confirmed=False))
        usage.extend(read(dest/f'{c}_{i}.json')['usage'] for i in (1,2) if (dest/f'{c}_{i}.json').exists())
    print(summary,extra,sep='\n')
    print(len(usage),sum(u['input_tokens'] for u in usage),sum(u['output_tokens'] for u in usage))
    print([r for r in records if r[6]])
    page="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>CJ 하위 5개사 검산</title><style>body{margin:4%;font:15px/1.7 system-ui;color:#143350}table{border-collapse:collapse;width:100%;white-space:nowrap;text-align:right}th,td{padding:8px 12px;border-bottom:1px solid #dce5ea}th{background:#183147;color:white}div{overflow:auto}td:first-child{text-align:left}tr:hover{background:#def5ed}</style><h1>CJ 하위 5개사 매출 대조</h1>2026년 1~9월 누적 · 원 단위 · 비례 배분 전. 푸드빌은 CJ 내부 두 표만 대조했습니다. 자체 연결매출을 CJ 그룹 외부매출로 확정하거나 다섯 회사를 합산하지 않습니다."""
    for file,title,h,rows in [
        ('summary','사업부 합계와 자체 연결 누적액 비교','기업 근거 행수 사업부합계 비교기준 차이 CJ표 CJ표합계',summary),
        ('parts','CJ가 기재한 회사별 내역과 비교','기업 사업부 출처셀 추출액 CJ셀 CJ표금액 차이 대조',records),
        ('bridge','대한통운 매출 재구성 · T80, T236, T229. 임대료는 차액으로 추정','부문 순매출 재화 용역 임대료추정',extra),
        ('audit','Luna의 추가 세분화 후보 검토 · 제외 또는 미확정 항목은 합산하지 않음','기업 후보 근거셀 금액 상위부문 검토',audit)]:
        with (dest/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.writer(stream);w.writerow(h.split());w.writerows(rows)
        def tr(tag,x):return '<tr>'+''.join(f'<{tag}>'+html.escape(f'{v:,}' if type(v)==int else str(v))+f'</{tag}>' for v in x)+'</tr>'
        page+='<h2>'+title+'</h2><div><table>'+tr('th',h.split())+''.join(tr('td',r) for r in rows)+'</table></div>'
    (dest/'index.html').write_text(page,encoding='utf8')
if __name__=='__main__':compare()

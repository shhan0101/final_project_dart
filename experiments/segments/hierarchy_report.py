"""Export metrics only after the immutable DART-side snapshot is verified."""
import csv,sys,html,shutil
from pathlib import Path
from theme_ledger import read_frozen

def fmt(v):
    return '—' if v is None else f'{v:,}'

def pct(n):
    return '—' if n is None else f'{n:.8f}%'

def groups(d):
    h=d['hierarchy']
    if not d['l']:return
    for name,parts in d['themes'].items():
        ids={r['parent'] for r in parts}
        nodes=[h['items'][i] for i in sorted(ids)]
        labels=[v['status'] for v in nodes]
        status=next(s for s in ['검토','분리 미확정','대표 분류 검토','통과','세분화 불필요'] if s in labels)
        delta=sum(v['delta'] for v in nodes)
        base=sum(v['raw'] for v in nodes)
        actual=sum(r['v'] for r in parts)
        split=all(v['split'] for v in nodes)
        refs=' · '.join(v['ref'] for n in nodes for v in n['links'])
        yield [d['name'],d['c'],name,status,' / '.join(dict.fromkeys(v['basis'] for v in nodes)),
            base,delta,base+delta,actual+delta,actual if split else None,actual-base if split else None,
            abs(actual-base)*100/base if split else None,refs,' · '.join(v['ref'] for v in parts),
            ' / '.join(dict.fromkeys(v.get('detail_basis','') for v in nodes))]

def export(root):
    ds=read_frozen(root)['companies']
    folder=root/'evaluation'
    folder.mkdir(exist_ok=True)
    segments=[];companies=[];body=''
    e=html.escape
    for d in sorted(ds,key=lambda o:-abs(o['hierarchy']['allocated'])-abs(o['hierarchy']['orphan'])):
        h=d['hierarchy'];target=h['company_final']['expected']
        gs=list(groups(d));segments.extend(gs)
        note=' · '.join(x['name']+' '+fmt(x['won'])+'원 ('+x['ref']+')' for x in h['unassigned'] if x['won'])
        companies.append([d['name'],d['c'],h['status'],target,h['raw_child_sum'],h['allocated'],h['orphan'],h['parent_total'],
            h['company_parents']['gap'],h['child_total'],h['company_final']['gap'],h['independent_count'],
            h['absolute_gap'],h['absolute_pct'],h['max_pct'],note])
        def tr(vals):return '<tr>'+''.join('<td>'+e(str(v))+'</td>' for v in vals)+'</tr>'
        body+='<details data-name="'+e(d['name']+' '+d['c'],quote=True)+'" data-type="'+('배분' if h['allocated'] else '미배분' if h['orphan'] else '없음')+'">'
        body+='<summary>'+e(d['name'])+' <small>'+d['c']+'</small>　'+e(h['status'])+' · 독립 분리 '+str(h['independent_count'])+'건</summary>'
        body+='<div class=roll>'+''.join('<div>'+k+'<b>'+fmt(v)+'</b></div>' for k,v in [('공시 전사 매출',target),('사업부 합계¹',h['parent_total']),('최종 행 합계¹',h['child_total']),('최종 차액',h['company_final']['gap'])])+'</div>'
        if h['allocated']:body+='<p>부문별 조정 '+fmt(h['allocated'])+'원 반영 · 전사에 다시 차감하지 않음</p>'
        if note:body+='<p>전사에만 반영한 미배분 조정　'+e(note)+'</p>'
        if not gs:body+='<p>사업부 표 없음 · 회사 합계만 참고</p>'
        else:
            body+='<div class=scroll><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in ['사업부','분리 판정','기준','원래 상위액','부문 조정','조정 후 상위액','최종 행 합계','독립 세부합²','차액²','절대오차율','조정 근거'])+'</tr></thead><tbody>'
            for g in gs:
                body+=tr(g[2:5]+[fmt(v) for v in g[5:11]]+[pct(g[11]),g[12]])
            body+='</tbody></table></div>'
        body+='<small>독립 검산 대상의 가중 절대오차율 '+pct(h['absolute_pct'])+'　최대오차율 '+pct(h['max_pct'])+'</small></details>'
    for name,head,values in [('company_checks','회사 코드 공시내부금액판정 전사기준원 최종행원본합계 부문조정원 전사미배분원 사업부합계조정후 사업부합계차액 최종합계조정후 최종차액 독립검산수 절대차액합 가중절대오차율% 최대오차율% 미배분근거',companies),
            ('segment_checks_v2','기업 코드 사업부 분리판정 기준 원상위액 부문조정 조정후상위액 최종행합계 독립세부합 차액 절대오차율% 조정셀 매출셀 세부기준',segments)]:
        with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(head.split());w.writerows(values)
    title=f'{len(ds)}개사 · 사업부 {len(segments)}개 · 독립 분리 {sum(h[9]!=None for h in segments)}개'
    page="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>계층별 매출 검산</title>
<style>body{margin:3vw auto;padding:0 3vw;max-width:1500px;background:#f3f7fa;font:15px/1.65 Malgun Gothic,system-ui;color:#17364c;font-variant-numeric:tabular-nums}header,b{font-size:18px;font-weight:bold;color:#075d57}details{background:white;padding:16px 20px;border:1px solid #d4e0ea;border-radius:12px;margin:10px 0}summary{font-weight:bold;cursor:pointer}small{color:#597187}p{color:#455e76}nav{display:flex;flex-wrap:wrap;gap:8px;position:sticky;top:0;background:#f3f7fa;padding:10px 0}input,select,button{font:inherit;color:inherit;background:white;padding:7px 12px;border:1px solid #b6c9da;border-radius:8px;cursor:pointer}.roll{display:flex;flex-wrap:wrap;gap:10px;margin:15px 0}.roll div{flex:1;padding:10px;background:#f1f8f8;border-radius:8px}b{display:block}.scroll{overflow:auto}table{margin:8px 0;width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px}td,th{text-align:right;padding:9px;border-bottom:1px solid #e0e9f2}th{background:#193c56;color:white}td:nth-child(-n+3){text-align:left}</style>
<header>2026년 3분기 누적 · 개발 표본 · 원 단위</header><h1>__TITLE__</h1>
<p>¹ 두 합계 모두 부문 조정과 미배분 조정을 한 번씩 반영합니다. 전사 오차율은 1% 미만 기준입니다. 금액 일치가 세부 분리 성공을 뜻하지 않습니다.<br>² 독립 분리한 사업부만 조정 전후 기준을 맞춰 오차를 계산합니다. 사업부별 5% 미만, 절대차액 합계 ÷ 독립 검산 상위액 합계 1% 미만입니다. 대시는 검산 대상이 없다는 뜻입니다. 세분화 불필요는 현재 분류기의 판단입니다.</p>
<nav><input id=q placeholder="회사명·종목코드"><select id=sel><option value="">전체</option><option>배분</option><option>미배분</option><option>없음</option></select><button id=toggle>전체 펼치기</button></nav>"""+body+"""<script>const rows=[...document.querySelectorAll('details')],q=document.querySelector('#q'),sel=document.querySelector('#sel'),btn=document.querySelector('#toggle');rows[0].open=true;q.oninput=sel.onchange=()=>{for(let x of rows)x.hidden=!x.dataset.name.toLowerCase().includes(q.value.toLowerCase())||(sel.value&&sel.value!==x.dataset.type)};btn.onclick=()=>{let open=rows.some(x=>!x.hidden&&!x.open);rows.forEach(x=>x.open=open);btn.innerText=open?'전체 접기':'전체 펼치기'}</script></html>"""
    (folder/'hierarchy.html').write_text(page.replace('__TITLE__',title),encoding='utf8')
    return folder

if __name__=='__main__':print(export(Path(sys.argv[1])))

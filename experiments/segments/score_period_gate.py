"""Run only after the independent extraction manifest exists."""
from period_gate import *
from collections import Counter
from html import escape as h
from hk100_source import out
def show(x):
    return '—' if x is None else f'{x:,}' if type(x)==int else h(str(x))
def write(name,rows):
    with (DEST/name).open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
m=read(DEST/'manifest.json')
assert len(m)==100 and all(sha(DEST/(c+'.json'))==v for c,v in m.items())
data=[];cards=[];excluded=[];cells=[];key=[]
for c,b in read(out/'source.json').items():
    assert sha(Path(b['path']))==b['sha']
    a=read(DEST/(c+'.json'))
    if not b['cols'][2]:
        excluded.append(dict(기업=b['name'],코드=c,사유='한경 FS-Q 2026년 9월 열 없음'))
        continue
    target=next((x['total'] for x in b['rows'] if x['metric']=='sales'),None)
    if target is not None:key.append(dict(기업=b['name'],코드=c,한경누적=target))
    amount=a.get('amount')
    gap=amount-target if target!=None and amount!=None else None
    status='한경 누적 없음' if target is None else '기간·범위 보류' if gap is None else '일치' if abs(gap)*1000<=abs(target) else '차이'
    s=a['statement']
    row=dict(기업=b['name'],코드=c,평가=status,기간검사=a['state'],공시기준=s.get('scope'),사용표=a.get('table'),추출누적=amount,한경누적=target,차이=gap,DART누적=s.get('TQA'),DART3개월=s.get('TQQ'),처리경로=' → '.join(a['steps']),공시참고=a['notice'],접수번호=a['receipt'])
    data.append(row)
    lines=[]
    for x in a['rows']:
        rec=dict(항목=x['name'],원표=x['value'],반기=x.get('prior',{}).get('krw'),당분기=x.get('q3'),누적=x['krw'])
        cells.append(dict(기업=b['name'],코드=c,표=a['table'],**rec,반기표=x.get('prior',{}).get('table'),반기셀=x.get('prior',{}).get('value'),반기접수번호=x.get('prior_receipt')))
        lines.append(rec)
    if lines:
        assert amount==sum(x['누적'] for x in lines)
        assert abs(amount-s['TQA'])*2<=len(lines)*SCALES[a['unit']]*(2 if lines[0]['반기']!=None else 1)
    sect=''.join('<tr>'+''.join('<td>'+show(v)+'</td>' for v in x.values())+'</tr>' for x in lines)
    link=f"""<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={a['rows'][0]['prior_receipt']}">반기 원문</a>""" if lines and lines[0]['반기']!=None else ''
    cards.append(f"""<details data-s="{status}" data-n="{h(b['name'])} {c}"><summary><b>{h(b['name'])}</b>　{status}　·　{show(amount)} 원　·　{row['처리경로']}</summary>
    <a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={a['receipt']}">분기 원문</a> {link}　{show(a.get('table'))}　{show(s.get('scope'))}　<a href="{Path(b['path']).resolve().as_uri()}">한경 원본</a>
    <p>DART 3개월 {show(s.get('TQQ'))}　/　누적 {show(s.get('TQA'))}　/　한경 누적 {show(target)}　/　한경 대비 차이 {show(gap)}</p>
    <p>{h(a['notice'])}</p><table><tr><th>항목</th><th>셀</th><th>반기</th><th>3개월</th><th>누적</th></tr>{sect}</table></details>""")
assert len(data)==91 and len(excluded)==9 and not {x['코드'] for x in excluded}&{x['코드'] for x in key}
for fn,rs in [('evaluation.csv',data),('excluded.csv',excluded),('answers.csv',key),('cells.csv',cells)]:write(fn,rs)
stats=Counter(x['평가'] for x in data)
print(stats,len(key),[(x['기업'],x['평가']) for x in data if x['평가']!='일치'])
options=''.join(f'<option value="{k}">{k} {v}</option>' for k,v in stats.items())
(DEST/'index.html').write_text("""<!doctype html><html lang="ko"><meta charset="utf-8"><title>누적매출 검산</title><style>body{max-width:1180px;margin:30px auto;background:#eff4f7;font:16px/1.6 Malgun Gothic,sans-serif;color:#133649}nav,details,input,select{background:white;border:1px solid #d6e2ea;border-radius:10px;padding:13px;margin:8px 0}nav{position:sticky;top:0}a{color:#006854}table{width:100%;text-align:right}td,th{padding:8px;border-bottom:1px solid #d6e2ea}summary{cursor:pointer}b{font-size:19px}</style><h1>2026년 1~9월 누적매출 검산</h1>
<p>한경 9월 열이 없는 9개사는 평가에서 제외했습니다. 원 단위 합계와 DART 기간을 먼저 확인하고 한경에이셀 누적액과 0.1% 기준으로 대조했습니다. 명칭 적합성과 사업부별 배분은 별도 검토 대상입니다.</p><p>"""+'　·　'.join(f'{k} {v}개사' for k,v in stats.items())+"""</p><nav><input id="q" placeholder="기업명 / 코드"><select id="s"><option value="">전체 91개사</option>"""+options+"""</select>　<a href="evaluation.csv">평가</a>　<a href="answers.csv">한경 답지</a>　<a href="excluded.csv">제외 목록</a>　<a href="cells.csv">추출 셀</a></nav>"""+''.join(cards)+"""<script>document.oninput=()=>{let s=document.querySelector('#s').value,q=document.querySelector('#q').value.toLowerCase();for(const d of document.querySelectorAll('details'))d.hidden=!!s&&s!==d.dataset.s||!d.dataset.n.toLowerCase().includes(q)}</script></html>""",encoding='utf8')


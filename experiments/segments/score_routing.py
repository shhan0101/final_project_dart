from route_replay import *
from revenue_key50 import extract
from html import escape as h
manifest=read(OUT/'manifest.json')
assert len(manifest)==100
assert all(hashlib.sha256((OUT/(c+'.json')).read_bytes()).hexdigest()==digest for c,digest in manifest.items())
data=[]
for r in csv.DictReader((BASE/'evaluation.csv').open(encoding='utf-8-sig')):
    a=read(OUT/(r['코드']+'.json'))
    scope='연결'
    target=int(r['연결매출']) if r['연결매출'] else None
    if '표 없음' in r['기준값오류']:
        scope='별도'
        target=next((x[5] for x in extract(a,separate=True) if x[4]=='2026.01~09'),None)
    result=sum(i['krw'] for i in a['cells']) if a['cells'] else None
    diff=result-target if result!=None and target!=None else None
    status='검토 필요' if result==None else '기준 없음' if target==None else '일치' if abs(diff)*2<=len(a['cells'])*SCALES[a['unit']] else '불일치'
    data.append(dict(기업=a['company'],기존=r['평가'],비교범위=scope,금액대조=status,표내검사=a['status'],최초표=a['first'],사용표=a['table'],추출액=result,비교액=target,차이=diff,기록=' → '.join(' '.join(i) for i in a['trace']),코드=a['code']))
print(Counter((r['비교범위'],r['금액대조']) for r in data))
print(Counter((r['기존'],r['금액대조']) for r in data))
for r in data:
    if r['기존']=='추출 실패' or r['비교범위']=='별도':print(r['기업'],r['금액대조'],r['차이'])
with (OUT/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def show(x):return f'{x:,}' if isinstance(x,int) else h(str(x or '—'))
html='<meta charset="utf-8"><title>재탐색 실험</title><style>body{font:15px/1.6 Malgun Gothic,sans-serif;color:#15354a;padding:20px}td,th{white-space:nowrap;padding:8px;border-bottom:1px solid #ddd}th{background:#16384b;color:white;position:sticky;top:0}tr:hover{background:#def3fa}input{padding:9px}</style><h1>사업부 매출 재탐색 실험 · 100개사</h1><p>기존 후보를 최대 3개까지 확인했습니다. 표내 검사는 같은 표의 합계와 비교하며 금액 대조는 추출을 끝낸 뒤 재무제표 매출과 비교합니다. 단위는 원입니다. 기업명을 누르면 해당 공시를 엽니다.</p><input placeholder="기업명, 별도, 불일치 등" oninput="for(let r of document.querySelectorAll(\'tbody tr\'))r.hidden=!r.textContent.includes(this.value)"><table><thead><tr>'+''.join('<th>'+k+'</th>' for k in data[0])+'</tr></thead><tbody>'
for r in data:
    n=read(OUT/(r['코드']+'.json'))['receipt']
    html+=f'<tr><td><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={n}">{h(r["기업"])}</a></td>'+''.join('<td>'+show(x)+'</td>' for x in list(r.values())[1:])+'</tr>'
(OUT/'index.html').write_text(html+'</tbody></table>',encoding='utf8')

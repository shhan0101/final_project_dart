from etf_universe import *
read=s.read
u=read(ROOT/'universe.json')
r=rows(ROOT/'review.csv')
m=[v for v in r if v['한경판정']=='미확정']
def get(v,k='python'):return read(ROOT/k/(v['코드']+'.json'))
down=read(ROOT/'downstream.json');au=read(ROOT/'audit.json');di=read(ROOT/'diagnostics.json')
def ok(x,t):return abs(x-t)*1000<=abs(t)
def verdict(x,v):
 if not x.get('rows'):return '미확정'
 return '일치' if ok(x['amount'],int(v['한경원'])) else '차이'
def ab(v):
 if not v['당기']:return [{ }]*4
 py=get(v);final=get(v,'final');p=get(v,'agent3')['payload']['plans'] if v['Agent3']!='미호출' else {}
 first=py if py['rows'] or not p else next(iter(p.values()))
 return [py,first,final,down[v['코드']]]
def rowok(x,h):
 if not x.get('rows') or not h or any(r[1]==None for r in h):return False
 return len(x['rows'])==len(h) and all(ok(i,j) for i,j in zip(sorted(r['krw'] for r in x['rows']),sorted(r[1] for r in h)))

from html import escape
from hashlib import sha256
manifest=read(ROOT/'manifest.json')
assert all(sha256((ROOT/'final'/(c+'.json')).read_bytes()).hexdigest()==v for c,v in manifest.items())
stats=[Counter() for _ in range(4)]
detail=[];compare=[]
for v in r:
 if not v['한경원']:continue
 c=v['코드'];xs=ab(v);h=get(v,'hk').get('rows')
 row=dict(기업=v['기업'],코드=c,한경원=v['한경원'],Agent3=v['Agent3'])
 for j,(label,x) in enumerate(zip(['기존Python','확장첫후보','Agent3기존','잠정포함'],xs)):
  val=verdict(x,v);stats[j][val]+=1
  hit=val=='일치' and rowok(x,h)
  stats[j]['행전체일치']+=hit
  row[label]=val;row[label+'표']=x.get('table','');row[label+'금액']=x.get('amount');row[label+'행일치']=hit
 compare.append(row)
 if v['한경판정']!='미확정':continue
 a=au.get(c,{});z=di.get(v['기업'],[]);hits=a.get('hits',[])
 reason=v['단계'];memo=''
 if reason=='누적 일치 표 미확보':
  tried={i[0] for i in z}
  if hits:reason='시도한 표에 누적액 셀 있음' if any(i[0] in tried for i in hits) else '추출 기록 밖 표에 누적액 셀 있음'
  elif any(i[2]=='표내 일치' for i in z):reason='표내 합계 일치, 전사 누적액 셀 미탐지'
  else:reason='표내 검산 미통과, 전사 누적액 셀 미탐지'
  memo=' / '.join(str(i[0])+' '+str(i[2])+' '+(f"{i[4]:,}원" if i[4]!=None else '') for i in z)
 elif reason=='누적 기준 없음':
  reason={'두산밥캣':'천 USD 표시','온코크로스':'기업 확장 영업수익 태그','칩스앤미디어':'영업수익에 GrossProfit 태그','이스트소프트':'영업수익에 GrossProfit 태그'}.get(v['기업'],'매출 계정명 변형')
  memo='공시 기준액 복구와 사업부 행 검산은 별도 단계'
 elif reason=='Agent 3 보류':
  plans=get(v,'agent3')['payload']['plans']
  reason='Python 기존 검산안 보류' if 'KEEP' in plans else '대안만 존재' if plans else '검산 후보 없음'
  memo=v['판정근거']
 else:memo='9월 결산. 2026.12.15까지 사업보고서 미확인'
 detail.append(dict(기업=v['기업'],코드=c,기존=v['단계'],세부=reason,재처리=val,표=x.get('table',''),후보금액=x.get('amount'),한경원=v['한경원'],
  공시누적원=a.get('statement',x.get('statement',{})).get('TQA'),근거=memo,일치셀=' / '.join(f'{i[0]} {i[1]} {i[2]}{i[3]}' for i in hits),
  항목=' / '.join(f"{i['name']} {i['krw']:,}원" for i in x.get('rows',[])),접수번호=v['당기']))
print(stats,Counter(o['재처리'] for o in detail))
assert len(detail)==97 and len(compare)==715
for file,rr in [('audit97',detail),('ab715',compare)]:
 with (ROOT/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as fp:
  w=csv.DictWriter(fp,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
html="""<!doctype html><meta charset=utf-8><title>누적 매출 미확정 97개사</title>
<style>body{max-width:1160px;margin:35px auto;color:#153248;background:#f1f5f8;font:16px/1.65 'Malgun Gothic',sans-serif}details,table,nav{background:white;padding:14px;margin:7px 0;border-radius:9px}summary{cursor:pointer;display:grid;grid-template-columns:24% 38% 15% 23%}a,b{color:#00736c}td,th{padding:4px 18px;text-align:right}input,select{padding:10px;border:1px solid #acbfce;border-radius:6px}nav{position:sticky;top:0}p{overflow-wrap:anywhere}</style>
<h1>미확정 97개사 재검토 · 2026년 1–9월</h1>
<h3>한경 FS-Q 715개사 · 누적액 허용 차이 0.1%</h3><table><tr><th>단계</th><th>일치</th><th>차이</th><th>미확정</th><th>합계와 모든 행 금액 일치</th></tr>"""
for label,stat in zip(['기존 Python','확장 후보 첫 순위','기존 Agent 3 적용','보류 후보 및 수정 후 재추출 포함'],stats):
 html+=f'<tr><td>{label}</td>'+''.join(f'<td>{stat[k]}</td>' for k in ['일치','차이','미확정','행전체일치'])+'</tr>'
html+="""</table>확장 후보 첫 순위는 기존 검산안을 우선하고 없으면 저장된 후보 중 첫 번째를 택한 모의 비교입니다. 행 비교는 이름을 무시하고 금액순으로 대조합니다. 항목이 없는 경우도 행 일치 집계에서 빠집니다.<p>아래의 재처리 금액은 잠정치입니다. 지역별·법인별 내역 등이 포함될 수 있으며 테마 집계에서는 제외합니다. 일치 셀은 숫자 탐색 결과로, 사업부별 표임을 보증하지 않습니다.</p>
<a href="audit97.csv">97개사 상세 CSV</a>　<a href="ab715.csv">715개사 비교 CSV</a>　<a href="index.html">기존 결과</a>
<nav><input placeholder="기업명·판단 근거 검색"> <select><option value="">모든 원인</option><option>Agent 3 보류</option><option>누적 일치 표 미확보</option><option>누적 기준 없음</option><option>대상 XML 없음</option></select> <select><option value="">모든 재처리 결과</option><option>일치</option><option>차이</option><option>미확정</option></select>　<output></output></nav>"""
for o in detail:
 def f(k):
  v=o[k];return f'{v:,}' if type(v)==int else escape(str(v or '—'))
 html+=f"""<details data-stage="{f('기존')}" data-status="{f('재처리')}"><summary><strong>{f('기업')} · {f('코드')}</strong><span>{f('세부')}</span><b>{f('재처리')}</b><span>{f('후보금액')}</span></summary>
 <p>{f('기존')} · 공시 누적 {f('공시누적원')} · 한경 {int(o['한경원']):,}원 · 후보 표 {f('표')}</p><p>{f('근거')}</p><p>누적액 일치 셀　{f('일치셀')}</p><p>{f('항목')}</p>"""
 if o['접수번호']:html+=f'<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={o["접수번호"]}">DART 원문 ↗</a>'
 html+='</details>'
html+="""<script>function run(){let [a,b]=document.querySelectorAll('select'),q=document.querySelector('input').value.toLowerCase(),n=0;for(let d of document.querySelectorAll('details')){d.hidden=!!((a.value&&a.value!=d.dataset.stage)||(b.value&&b.value!=d.dataset.status)||!d.textContent.toLowerCase().includes(q));if(!d.hidden)n++}document.querySelector('output').textContent=n+'개사'}document.querySelector('nav').oninput=run;run()</script>"""
(ROOT/'audit97.html').write_text(html,encoding='utf8')


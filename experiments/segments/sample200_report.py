from sample200_replay import base,s,sample,hashlib
from etf_key import source
from etf_universe import ROOT,rows,Counter,csv
from html import escape
man=s.read(base/'manifest.json')
assert set(man)==set(sample) and len(man)==200
old={x['코드']:x for x in rows(ROOT/'recovered715.csv')}
out=[];cards=[]
def fmt(x):return f'{x:,}' if x!=None else '—'
def eq(x,t):return x!=None and t!=None and abs(x-t)*1000<=abs(t)
for c in sample:
 stage,sha=man[c];fn=c+'.json';p=base/stage/fn
 assert sha==hashlib.sha256(p.read_bytes()).hexdigest()
 a=s.read(p);first=s.read(base/'first'/fn);key=source(c)
 h=key.get('rows',[]);t=key.get('target');val=a.get('amount')
 rs=a['rows'];assert not rs or sum(i['krw'] for i in rs)==val
 status='평가 제외' if t==None else '미확정' if val==None else '일치' if eq(val,t) else '차이'
 detail='비교 불가' if not rs or not h or any(i[1]==None for i in h) else '행 수 다름' if len(h)!=len(rs) else '행 금액 일치' if all(eq(x,y) for x,y in zip(sorted(i['krw'] for i in rs),sorted(i[1] for i in h))) else '행 금액 차이'
 path='Python 추가 검산' if stage=='local' else ('Python 1차' if rs else '기준액 없음' if a['statement'].get('TQA') is None else '기준액 0원' if a['statement'].get('TQA')==0 else '분해 미확정')
 d=dict(기업=a['company'],코드=c,경로=path,표=a.get('table',''),분류=a.get('scope','추가 검산' if rs else '미확정'),추출원=val,한경원=t,합계=status,차이원=val-t if t!=None and val!=None else None,행비교=detail,기존판정=old.get(c,{}).get('추가탐색후','제외'),기존표=old.get(c,{}).get('표',''),제외사유=key['reason'],항목=' / '.join(i['name']+' '+fmt(i['krw']) for i in rs),공시=a['receipt'])
 out.append(d)
 table=''.join(f"<tr><td>{escape(i['name'])}</td><td>{fmt(i['krw'])}</td><td>{i.get('table',d['표'])} {i['value']}</td></tr>" for i in rs)
 hk=''.join(f'<tr><td>{escape(i)}</td><td>{fmt(x)}</td><td>FS-Q {j}행</td></tr>' for i,x,j in h)
 cards.append(f"""<details><summary><strong>{escape(d['기업'])}</strong><span>{d['분류']}</span><span>{fmt(val)}</span><span>{fmt(t)}</span><b>{status}</b></summary>
 <article>{path} · {d['표']} · {escape(a.get('method',''))} · {detail} · {key['reason']} <a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={a['receipt']}">DART 원문 ↗</a>
 <p>이전 실행 {d['기존표']} {d['기존판정']}　/　한경과 차이 {fmt(d['차이원'])}원</p><div><section>공시 원문 셀<table>{table}</table></section><section>한경 분기 합산<table>{hk}</table></section></div></article></details>""")
with (base/'result.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.DictWriter(fp,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
for k in ['합계','행비교','기존판정','분류','경로']:print(k,Counter(d[k] for d in out))
print(Counter((d['경로'],d['합계']) for d in out))
print([(d['기업'],d['합계'],d['기존판정'],d['차이원'],d['제외사유']) for d in out if d['합계']=='차이' or d['합계']=='미확정'])
stats='　·　'.join(f'{k} {v}개사' for k,v in Counter(d['합계'] for d in out).items())
page="""<!doctype html><html lang=ko><meta charset=utf-8><title>200개사 재실행</title><style>body{max-width:1150px;margin:35px auto;background:#eef3f8;color:#17324a;font:16px/1.7 'Malgun Gothic',sans-serif}details{background:white;margin:6px 0;border-radius:10px}summary,header{display:grid;grid-template-columns:1.3fr 1fr 1fr 1fr .6fr;gap:12px;cursor:pointer;padding:14px}article{padding:18px}div{display:grid;grid-template-columns:1fr 1fr;gap:20px}a,b,h2{color:#007767}table{width:100%;font-size:14px}td{background:#f3f6fa;padding:6px}summary:hover{background:#dcf4ed}@media(max-width:800px){summary,header{grid-template-columns:1fr 1fr}div{display:block}}</style><h1>2026년 3분기 누적 매출 · 무작위 200개사</h1><h2>"""+stats+"""</h2>표본 시드 20261215 · 한경 FS-Q 1~3분기 합계 대비 0.1% 이내 · 금액 단위 원<br>기업명을 누르면 공시 셀과 한경 항목을 볼 수 있습니다. 행 비교는 이름을 제외하고 금액순으로 대조합니다. 직전 30개사 제외. API 키 지출 한도에 도달해 최초 요청에서 중단했고, Python으로 추가 검산했습니다. 모든 결과는 검토용 후보입니다. <a href="result.csv">CSV 다운로드</a><nav><input placeholder="기업명·사업 항목 검색"><select><option value="">전체 결과</option><option>일치</option><option>차이</option><option>미확정</option><option>평가 제외</option></select> <output>200개사</output></nav><header>기업<span>분류</span><span>추출액</span><span>한경 누적액</span><span>합계</span></header>"""+''.join(cards)+"""<script>document.querySelector('nav').oninput=()=>{let q=document.querySelector('input').value.toLowerCase(),v=document.querySelector('select').value,n=0;for(let e of document.querySelectorAll('details')){e.hidden=!e.textContent.toLowerCase().includes(q)||!!(v&&v!==e.querySelector('b').textContent);if(!e.hidden)n++}document.querySelector('output').textContent=n+'개사'}</script></html>"""
(base/'index.html').write_text(page,encoding='utf8')
assert page.count('<details>')==200




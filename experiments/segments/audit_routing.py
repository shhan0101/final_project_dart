"""Display recorded predictions and selected source cells. Never modifies the run."""
from route_replay import *
from html import escape as esc
def fmt(x):
    return f'{x:,}' if isinstance(x,(int,float)) else esc(str(x or '—'))
def csvrows(p):
    with p.open(encoding='utf-8-sig') as file:return list(csv.DictReader(file))
notes={
'네오위즈홀딩스':'지주사업·게임사업 등 상위 부문명이 빠지고 국내·해외가 명칭으로 사용됨',
'이랜텍':'전사 아래 품목별 금액에 전사만 반복됨',
'JB금융지주':'신탁계정 운용항목의 평균잔액을 매출로 잘못 선택',
'케이뱅크':'영업손익·판매비와관리비 등이 추출되어 매출로 사용 불가',
'일진하이솔루스':'3개월과 누적을 중복 합산',
'효성중공업':'외부매출액 대신 총매출액을 읽어 내부매출 포함',
'서울반도체':'연결제거 후 순매출 대신 제거 전 매출 사용',
'에이팩트':'2026년 대신 첫 금액 열인 2024년 사용',
'태성':'별도 매출표와 연결 기준이 다르고 외화 병기 금액 누락',
'무학':'기타부문만 추출해 주류 관련 보고부문 누락',
'한국자산신탁':'수수료수익만 포함한 표 선택',
'솔루스첨단소재':'계속·중단영업 헤더 포함. 범위 확인 필요',
'현대사료':'공시표 합계와 일치. 재무제표와의 차이 원인 미확정',
'웹젠':'공시표 합계와 일치. 재무제표와의 차이 원인 미확정',
'태웅':'수요산업별 매출을 제품으로 반복 추출. 기간 확인 필요'}
rs=csvrows(OUT/'comparison.csv')
manifest=read(OUT/'manifest.json')
cards=[];audit=[];stats=Counter()
for r in rs:
    p=OUT/(r['코드']+'.json')
    assert hashlib.sha256(p.read_bytes()).hexdigest()==manifest[r['코드']]
    a=read(p);name=a['company'];st=r['금액대조']
    names=[x['name'] for x in a['cells']]
    rep=len(names)>len(set(map(flat,names)))
    stats[st,rep]+=1
    tol=len(names)*SCALES[a['unit']]/2 if names else None
    rate=100*int(r['차이'])/int(r['비교액']) if r['차이'] and int(r['비교액']) else None
    rate='—' if rate is None else f'{rate:+.4f}%'
    if r['차이']:assert (abs(int(r['차이']))<=tol)==(st=='일치')
    note=notes.get(name,'')
    flag='명칭 반복' if rep else ''
    audit.append(dict(**r,표시단위=a.get('unit',''),허용차_원=tol,차이율=rate,추출명칭=' | '.join(names),점검=flag,관찰=note))
    refs=''
    f=Filing(a['code'],a['receipt'])
    for tid in [a['table']] if a['table'] else [v[0] for v in a['trace']]:
        t=f.tables[tid];lines=t.grid
        hits={x[k] for x in a['cells'] for k in ['label','value']}
        assert all(t.cells[x['label']]==x['name'] and t.cells[x['value']]==x['raw'] for x in a['cells'])
        text=''.join('<p>'+re.sub(r'(R\d+C\d+)=',lambda m:'<mark>'+m[1]+'</mark>=' if m[1] in hits else m[0],esc(line))+'</p>' for line in lines)
        refs+=f'<details><summary>{tid} 원표 · {esc(f.sections[t.section][0])}</summary><div class="raw">{esc(t.pre)}{text}{esc(t.post)}</div></details>'
    body=''.join(f"<tr><td>{esc(x['name'])}</td><td>{x['label']}</td><td>{esc(x['raw'])}</td><td>{x['value']}</td><td>{fmt(x['krw'])}</td></tr>" for x in a['cells'])
    nums='　'.join(k+' '+fmt(int(r[k]) if r[k] else None) for k in ('추출액','비교액','차이'))
    cards.append(f'''<details data-status="{st}" data-name="{esc(name)} {a['code']}"><summary><b>{esc(name)}</b>　{st}　{r['표내검사']}　{rate}　{flag}</summary>
    <p><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={a['receipt']}">DART 원문</a>　{esc(r['기록'])}</p>
    <p>{r['비교범위']} 기준 · 원 단위　{nums}　허용차 ±{fmt(tol)}</p><strong>{esc(note)}</strong>
    <div class="scroll"><table><tr><th>추출 명칭</th><th>명칭 셀</th><th>원문 금액</th><th>금액 셀</th><th>원 단위</th></tr>{body}</table></div>{refs}</details>''')
assert len(cards)==100
with (OUT/'audit.csv').open('w',encoding='utf-8-sig',newline='') as fp:
    w=csv.DictWriter(fp,fieldnames=audit[0]);w.writeheader();w.writerows(audit)
print(stats)
(OUT/'audit.html').write_text('''<!doctype html><html lang="ko"><meta charset="utf-8"><title>100개사 추출 감사</title><style>body{font:16px/1.6 Malgun Gothic,sans-serif;max-width:1150px;margin:36px auto;background:#eff4f8;color:#193b54}details,nav,select,input{padding:13px;margin:8px 0;background:white;border:1px solid #ccd9e4;border-radius:9px}nav{position:sticky;top:0}summary{cursor:pointer}b{font-size:19px}strong{color:#a34117}table{width:100%;text-align:left}th,td{padding:6px;border-bottom:1px solid #ddd}th,mark{background:#ccf4ec}.scroll,.raw{overflow:auto;max-height:450px}.raw{font:14px/1.65 monospace}</style><h1>사업부 매출 · 100개사 원표 점검</h1>
<p>금액 일치 77 · 불일치 11 · 기준 없음 7 · 검토 필요 5</p>
<p>사업부명 정답지는 없습니다. 명칭 반복은 검토 신호이며 조정 항목이나 지역 구분 때문에 같은 명칭이 여러 번 나올 수 있습니다. 금액 차이율은 (추출액 − 비교액) ÷ 비교액입니다.</p><nav><input id="q" placeholder="기업명 / 코드"><select id="s"><option value="">전체</option><option>일치</option><option>불일치</option><option>검토 필요</option><option>기준 없음</option></select> <a href="audit.csv">CSV</a></nav><main>'''+''.join(cards)+'''</main><script>document.oninput=()=>{const q=document.querySelector('#q').value.toLowerCase(),s=document.querySelector('#s').value;for(let d of document.querySelectorAll('main>details'))d.hidden=!d.dataset.name.toLowerCase().includes(q)||s&&d.dataset.status!==s}</script></html>''',encoding='utf8')

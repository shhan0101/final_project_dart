from code765 import *
from etf_universe import rows,XML
from collections import defaultdict,Counter
import re
w=root/sys.argv[1]
r=rows(w/'companies.csv');hk=read(w/'fsq.json');u=read(root/'universe.json')
def orig(v):return read(w/'output'/(v['코드']+'.json'))
def select(k):return [v for v in r if v['합계판정']==k]
diff=[v for v in select('합계 일치') if v['행비교']=='행 수 다름']
def norm(n):return re.sub(r'\s+','',n).lower()
def adj(n):return len(norm(n))<35 and bool(re.search('제거|조정|상계|내부거래|내부매출|부문간|중단영업|부문사이|연결차감|내부수익|매출할인',norm(n)))
def eff(v):return [x for x in orig(v)['rows'] if x['krw']!=0 and not adj(x['name'])]
def names(v):return set(norm(x['name']) for x in eff(v))
from table_search50 import flat,clean
from etf_key import load_workbook,closing,won
def periods(v):
 c=v['코드'];p=next(Path('results').glob('epic_excel*/'+c+'.xlsx'))
 with closing(load_workbook(p,read_only=True,data_only=True)) as wb:q=list(wb['FS-Q'].values)
 cols={x.month:j for j,x in enumerate(q[6]) if getattr(x,'year',0)==2026}
 return [won(q[8][cols[m]]) if m in cols and type(q[8][cols[m]]) in (int,float) else None for m in (3,6,9)]
def xml(v,k):
 c=v['코드'];return (XML/'main'/c/(u[c][k]+'.xml')).read_text(encoding='utf8')
def fs(v,k):
 return xml(v,k).partition('AASSOCNOTE="D-0-3-2-0"')[2].partition('AASSOCNOTE="D-0-3-3-0"')[0]
def inc(v,k):
 return next((flat(clean(t)) for t in re.findall(r'<TABLE .*?</TABLE>',fs(v,k),re.S) if '3개월' in t and '누적' in t or k=='q1' and ('매출액' in t or '영업수익' in t or '매출 및' in t)), '')
def extract(v,k):
 sec=fs(v,k)
 tab=next(t for t in re.findall(r'<TABLE .*?</TABLE>',sec,re.S) if '누적' in t and '3개월' in t)
 unit=1000000 if '백만원' in flat(clean(sec[:sec.find(tab)]))[-90:] else 1
 lines=[]
 for tr in re.findall(r'<TR\b.*?</TR>',tab,re.S):
  vals=re.findall(r'<TE\b[^>]*ACONTEXT="CFY2026d[^"]+"[^>]*>(.*?)</TE>',tr,re.S)
  if len(vals)>=2:lines.append((flat(clean(tr))[:12],*[int(clean(x).replace(',','').replace('(','-').replace(')',''))*unit if clean(x).strip('-,').replace(',','').isdigit() else 0 for x in vals[:2]]))
 return lines

import csv
from html import escape
from table_search50 import Filing
from code765_key import verify
verify(w)
reasons={
'두산':'반기 주석에 두산로지스틱스솔루션 중단영업 분류 명시',
'솔루스첨단소재':'반기 지분 매각 및 중단영업 재작성 언급',
'케이씨씨':'반기 세종공장 가동 중단 관련 손익 재작성 명시',
'코나아이':'1분기 공시와 반기에서 역산한 1분기 사이 차이. 세부 사유 미확인',
'삼성SDI':'미국 생산 세액공제 AMPC 표시를 매출액 및 기타수익으로 변경',
'서진시스템':'중단영업 공시 확인. 차액 전액의 귀속은 미확인',
'컴투스':'컴투스엔 일부 지분 매각 결정 및 콘텐츠 사업 중단영업 분류',
'코오롱인더':'매출 합계가 중단사업 제외 계속사업 기준이라고 명시',
'한화':'분할신설회사 승계 사업 손익을 중단영업으로 분류',
'한화시스템':'Philly Shipyard 매출 미반영 명시',
'현대무벡스':'매각예정 및 중단영업 분류, 주석 25',
'현대엘리베이터':'연결 주석 29 중단영업. 현대무벡스와 차액 유사',
'한미사이언스':'한경과 공시 차액이 1·3분기 지분법이익 합과 근사. 2분기는 영업수익만 일치',
'SK스퀘어':'세 분기 모두 영업수익에 지분법이익을 더하면 한경과 일치',
'LX홀딩스':'세 분기 모두 영업수익에 지분법이익을 더하면 한경과 일치'}
miss={'GS피앤엘':'T89 부문 매출과 매출액 및 지분법이익 범위 대사 필요','HDC':'T238 부문별 내부거래 제거 전 금액과 연결조정 열 혼재','HL만도':'T10 자동차부품 및 기타의 국가별 매출','POSCO홀딩스':'T7 부문마다 단순합계·내부거래제거·순액 반복','SK아이이테크놀로지':'T7 LiBS 단일 품목','두산밥캣':'재무제표 천 USD 표시. 원화 기준액 미확보','리가켐바이오':'T527 총액 아래 상품매출과 기술이전수익이 위치. 하향 탐색 필요','미원에스씨':'T26 에너지경화수지 및 기타 100% 한 줄','서울반도체':'T7 LED 제조 단일 행에 연결 제거 전후 금액 병기','에이블씨엔씨':'T13 제품·지역·연결조정이 한 표에 혼재','원익머트리얼즈':'T105 지역, T276 수익 인식 시점','이수페타시스':'T45 총액, T797 국가별 수익','지투지바이오':'T16 기술이전·연구용역 등 통합 100% 한 줄','큐리오시스':'T180 단일 사업부문 명칭 미확인, T182 지역별','티엘비':'T38 인쇄회로기판 100% 한 줄','파크시스템스':'T55 수주, T142 국내외, T267 수익 인식 시점','퍼스텍':'T6 단일 제조 부문, 매출액 및 비율 병기','한국자산신탁':'수익 유형별 5개 표 합산이 필요. 단독 표 총액 미탐지','한국토지신탁':'T19 고유·신탁계정 범위 달라 단순 합산 불가','한미반도체':'T29 장비와 Conversion Kit 두 줄에 제품명 대신 상표·용도 열 혼재','한스바이오메드':'9월 결산, 보유 9월 분기 XML 없음','한온시스템':'T12 열관리시스템 지역별 금액'}
manual={'인텍플러스':'T44 제품은 상위 매출유형. 반도체·디스플레이 외관검사 두 금액이 각각 남아 있음','유니슨':'풍력발전사업의 수출·내수 두 행. 기타는 0원','진성티이씨':'건설중장비 부품의 매출유형·내수·수출 행. 한경은 지역별','두산퓨얼셀':'친환경 상용차 0원. 발전용 연료전지와 조정액','셀비온':'의약품만 당기 매출 존재. 기타는 0원','선익시스템':'신기술금융 0원. 한경은 OLED 장비와 상품·서비스 세분','웹젠':'T27 공시 요약 자체가 게임사업 및 기타 한 항목. 한경은 게임·기타 분리','씨엠티엑스':'T329 제품매출 한 줄. 한경은 부품별 4개','한전KPS':'T147 연결실체 전체 수익 한 줄. 한경은 화력·원자력 등 7행','신세계':'총매출액과 특정매입원가가 선택됨. T80 백화점·면세업 등 부문 열을 놓침','젬백스':'용도 설명이 명칭으로 선택된 행 있음. 원문 열 재검토'}
def export(file,data):
 with (w/file).open('w',encoding='utf-8-sig',newline='') as fp:
  d=csv.DictWriter(fp,fieldnames=list(data[0]));d.writeheader();d.writerows(data)
out=[];gap=[];cards=[]
for v in select('금액 차이')+select('미확정')+select('평가 제외')+diff:
 n=v['기업'];c=v['코드'];a=orig(v);key=v['합계판정'];extra='';detail='';focus=''
 if key=='금액 차이':
  q=periods(v);z=[extract(v,k)[0] for k in ['q1','half','q3']]
  dev=[x-i[1] for x,i in zip(q,z)]
  h=z[1][2]-z[0][1]-z[1][1];s3=z[2][2]-z[1][2]-z[2][1]
  assert z[2][2]==a['statement']['TQA']
  reason='지분법이익 포함 범위' if max(map(abs,dev))>10000 else '반기 누적부터 차이' if abs(h)>1000000 else '3분기 누적부터 차이'
  detail=reasons[n]
  gap.append(dict(회사=n,구분=reason,한경1Q=q[0],한경2Q=q[1],한경3Q=q[2],공시1Q=z[0][1],공시2Q=z[1][1],공시3Q=z[2][1],공시반기누적=z[1][2],공시9월누적=z[2][2],반기누적변동=h,구월누적변동=s3,추출액차이=v['차이원'],공시단서=detail))
  extra=f'<p>한경 분기별 금액　{" / ".join(f"{i:,}" for i in q)}원<br>공시 분기별 금액　{" / ".join(f"{i[1]:,}" for i in z)}원<br>반기 누적 − 1·2분기 단독 합　{h:,}원<br>9월 누적 − 반기 누적 − 3분기 단독　{s3:,}원</p>'
 elif key=='미확정':
  detail=miss[n]
  reason=next(k for k,ls in [('단일 항목 처리','SK아이이테크놀로지 미원에스씨 서울반도체 지투지바이오 티엘비 퍼스텍'),('부문·조정·다단 표','HDC POSCO홀딩스 리가켐바이오 에이블씨엔씨 한미반도체'),('지역·총액·인식시점','HL만도 원익머트리얼즈 이수페타시스 큐리오시스 파크시스템스 한온시스템'),('계정 범위·복수표','GS피앤엘 한국자산신탁 한국토지신탁'),('외화 표시','두산밥캣'),('결산기·XML','한스바이오메드')] if n in ls.split())
 elif key=='평가 제외':
  reason=v['평가제외사유']
  detail='한경 파일 없음' if reason=='엑셀 없음' else '한경 FS-Q 매출 확인 불가 월 '+', '.join(str(m)+'월' for m,x in zip([3,6,9],periods(v)) if x==None)
 else:
  key='행 수 다름';detail=manual.get(n,'')
  reason='원본 추출 1행' if len(a['rows'])==1 else '조정·0원 외 1행' if len(eff(v))==1 else '같은 상위 명칭 반복' if len(names(v))==1 else '총액과 원가' if n=='신세계' else '복수 명칭·행 유지'
  if n in manual:focus='점검'
  if n in manual:
   f=Filing(c,v['접수번호'],extra_revenue=True);t=f.tables[v['표']]
   extra='<details><summary>선택 표 원문 · 셀 좌표</summary><pre>'+escape('\n'.join(t.grid))+'</pre></details>'
 out.append(dict(기업=n,코드=c,판정=key,세부=reason,확인내용=detail,원본추출행=v['추출행'],한경행=v['한경행'],표=v['표'],차이원=v['차이원'],점검=focus))
 links='　'.join(f'<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={u[c][k]}" target="_blank">{l} ↗</a>' for k,l in [('q1','1분기'),('half','반기'),('q3','3분기')] if k in u[c])
 left=''.join(f"<tr><td>{escape(i['name'])}</td><td>{i['krw']:,}</td><td>{escape(i['value'])}</td></tr>" for i in a['rows'])
 right=''.join(f"<tr><td>{escape(nm)}</td><td>{format(val,',') if val!=None else '—'}</td><td>{j}행</td></tr>" for nm,val,j in hk[c].get('rows',[]))
 cards.append(f"""<details class="case" data-key="{key}" data-type="{reason}"><summary><b>{escape(n)}</b><span>{key}</span><span>{reason}</span><span>{v['추출행']} / {v['한경행']}행</span></summary><article>{links}<p>{escape(detail)}</p>{extra}<div><section>추출 원본 행 · {v['표']}<table>{left}</table></section><section>한경 FS-Q<table>{right}</table></section></div></article></details>""")
assert len(out)==427 and len(gap)==15
export('diagnosis427.csv',out);export('quarter15.csv',gap)
print(Counter(i['세부'] for i in out))
page="""<!doctype html><html lang=ko><meta charset=utf-8><title>사업부 원본 행 검토</title><style>body{font:15px/1.75 'Malgun Gothic',sans-serif;max-width:1180px;margin:30px auto;background:#f1f5f9;color:#17364a}details,nav{background:white;border-radius:9px;margin:6px 0}nav,article,summary{padding:14px}summary{cursor:pointer}summary:hover{background:#d9f5ef}.case>summary,article div{display:grid;grid-template-columns:1fr 1fr 1.4fr .6fr;gap:10px}article div{grid-template-columns:1fr 1fr}table{width:100%;font-size:14px}td{background:#eff5f7;padding:6px}td:nth-child(2){text-align:right}nav{position:sticky;top:0}select,input{padding:9px;margin:3px;border:1px solid #abc;border-radius:6px}b,a{color:#007865}pre{white-space:pre-wrap;overflow-wrap:anywhere}@media(max-width:800px){article div,.case>summary{display:block}span{display:block}nav{position:static}}</style>
<h1>사업부 매출 원본 행 검토</h1>추출 행 / 한경 행 · 단위 원 · 동일한 이름도 행별로 표시합니다. 행 수가 다른 기업은 합계 일치 340개사 기준입니다. 복수 명칭은 정확성 확인을 의미하지 않습니다.<br>분기 누적 변동은 금액 차이가 생긴 시점을 보여줍니다. 주석의 중단영업 언급만으로 차액 전부를 특정 사업에 귀속할 수는 없습니다.<p><a href="diagnosis427.csv">427개사 진단</a>　<a href="quarter15.csv">15개사 분기 대사</a></p><nav><input placeholder="기업·항목 검색">"""
for field in ['판정','세부']:
 page+='<select><option value="">전체 '+field+'</option>'+''.join(f'<option value="{k}">{k} ({ct})</option>' for k,ct in Counter(i[field] for i in out).items())+'</select>'
page+='<output></output></nav>'+''.join(cards)+"""<script>function update(){let [a,b]=document.querySelectorAll('select'),q=document.querySelector('input').value.toLowerCase(),n=0;for(let e of document.querySelectorAll('.case')){e.hidden=!!((a.value&&a.value!==e.dataset.key)||(b.value&&b.value!==e.dataset.type)||!e.textContent.toLowerCase().includes(q));if(!e.hidden)n++}document.querySelector('output').textContent=n+'개사'}document.querySelector('nav').oninput=update;update()</script></html>"""
(w/'reasons.html').write_text(page,encoding='utf8')


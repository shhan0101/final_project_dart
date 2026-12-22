"""Evaluation only. Run in experiments/segments. Never imported by extraction."""
from pipeline_paths import DART_XML
import csv,io,hashlib,json,re,collections
from pathlib import Path
base=Path('results')
dest=base/'evaluation_only/q3_totals'
def pinned(f,key):
 b=f.read_bytes()
 if hashlib.sha256(b).hexdigest()!=key: raise ValueError(f)
 return b
m=json.loads((dest/'manifest.json').read_bytes())
rows=[r for r in csv.DictReader(io.StringIO(pinned(dest/'comparison.csv',m['comparison']).decode('utf-8-sig'))) if r['판정']=='1% 초과']
assert len(rows)==42
ph='32ff643216bb03bf204068736f320a8386c95c20f22449e9970cfc0714d6d0d5'
filings={(r['code'],r['month']):r for r in json.loads(pinned(base/'statement_diagnostics'/(ph+'.json'),ph))['rows']}
def facts(r,tag):
 return [x for x in filings.get((r['종목코드'],{'FQA':'2026.03','HYA':'2026.06','HYQ':'2026.06','TQA':'2026.09','TQQ':'2026.09'}[tag]),{}).get('rows',[]) if x[:2]==[r['공시범위'],tag]]
def rev(r,tag):
 return next((x for x in facts(r,tag) if x[2]=='ifrs-full_Revenue' or re.match(r'^(?:[ⅠⅡI1.]+)?(?:매출액|영업수익|수익\(매출액\))',x[3])),None)

def lines(i,m):
 c=rows[i]['종목코드']
 f=filings[c,'2026.'+m]
 raw=pinned(DART_XML.joinpath(c,f['receipt']+'.xml'),f['sha'])
 for j,l in enumerate(raw.decode('utf-8-sig').splitlines(),1):
  t=re.sub(r'\s+','',re.sub('<[^>]*>','',l))
  if t:yield j,t

notes="""DH오토넥스 중단 069933 멕시코 가전 종속기업 매각. 반기 주석 8683행 매출 980,145천 원과 차액이 천 원 단위로 일치.
한화 중단 09645 분할신설회사로 승계한 리조트·갤러리아·모멘텀 등 관련 손익을 중단영업으로 분류.
우양피앤엘 범위 096000 3분기에 최초 연결재무제표 작성. 상반기 별도 16,290.95와 3분기 연결에서 역산한 상반기 68,407.18의 차이. 최초 연결만으로 산정 방식까지 확정할 수 없음.
삼성SDI 표시 060 반기 기타영업수익 188,137.26이 차액과 일치. 3분기 첫 행이 매출액 및 기타수익으로 바뀌고 영업손익은 그대로.
한미사이언스 지분법 090 1·3분기 차액이 각각 지분법이익 21,918.31과 7,177.71에 대응. 2분기는 지분법이익 37,816.71을 더하지 않아야 일치.
KC그린홀딩스 중단 0914207 종속기업 지분 매각과 중단영업 표시를 공시. 주석에 전기 사건도 섞여 있어 이번 차액 귀속은 미확정.
태림포장 중단 092597 골판지원지 사업 양도에 따라 관련 손익을 중단영업으로 작성.
NICE 중단 0631800 화해글로벌 지분을 매각예정자산 및 중단영업으로 분류.
콘텐트리중앙 중단 094621 메가박스중앙 등 지배력 상실. 45047행 차감액 139,477,057,092원과 일치.
한화시스템 중단 09337 필리조선소 처분 의결에 따라 해당 매출이 반영되지 않는다고 명시.
솔루스첨단소재 중단 064071 룩셈부르크 동박사 지분 매각으로 중단영업 반영.
LX홀딩스 지분법 090 세 분기 모두 영업수익에 지분법이익을 더하면 일치. 누적 114,362이며 손실 차감 후 손익은 114,294.
SK스퀘어 지분법 090 세 분기 모두 영업수익에 지분법이익을 더하면 일치. 누적 35,617,825이며 순지분법손익은 35,537,334.
베뉴지 중단 062258 관광호텔업 지분율 변동으로 연결 제외 및 중단사업 분류.
GMI벤처 미확정 090 상반기 대비 영업수익과 영업이익이 각각 236.87 감소. 영업비용은 동일. 조정 사유 미확인.
동화기업 중단 093015 말레이시아 종속기업 영업 중단. 반기 원문 수익 행을 직접 확인.
엠케이전자 중단 068097 동부엔텍 지분 매각 결의·계약에 따라 환경관리부문을 중단영업으로 분류.
서울평가정보 중단 095209 서울신용평가의 지배력 상실일까지 경영성과를 중단영업으로 표시.
케이바이오랩스 범위 030 한경 1분기는 당시 연결 15,869.05와 일치. 3분기와 동일한 별도 기준 1분기는 9,505.40.
비엘팜텍 미확정 060 반기에서 역산한 1분기 매출·매출총이익·영업이익이 모두 856.80 감소. 거래 근거 미확인.
컴투스 중단 09392 컴투스엔 일부 지분 매각 결정에 따라 콘텐츠 기획·제작 등 중단영업 분류.
아이티엠반도체 중단 064332 주요 거래처와 거래 중단 후 해당 사업 손익 재분류.
웨이브일렉트로 미확정 060 매출원가 그대로 매출·매출총이익·영업이익이 1,045.30씩 감소. 원인 미확인.
씨유메디칼 미확정 060 매출 1,028.31과 원가 787.23이 함께 감소. 매출총이익은 241.08 감소. 사유 미확인.
티피씨글로벌 중단 062490 감속기 부문 지배력 상실. 6919행 차감액 3,285,532천 원과 대응.
서진시스템 중단 09410 9월 30일 이사회 결의에 따른 일부 중단사업을 매출에 반영했다고 명시.
육일씨엔에쓰 중단 093529 정밀화학 부문 중단영업. 7327행 11,186,692천 원과 대응.
아인스팩씨엔에스 중단 069707 주석 38 관련 중단영업 비용과 손익계산서상 중단영업 확인. 해당 매출액의 직접 대응은 미확정.
라파스 표시 090 수익·매출원가가 각각 282.06 증가해 매출총이익 변화 없음. 총액·순액 표시 가능성, 거래 원인 미확인.
한국첨단솔루션 중단 06346 지분 전량 처분으로 연결 제외. 주석 41 중단영업 참조 명시.
DSC인베스트먼트 표시 090 반기 투자조합수익·비용이 각각 540.39 감소. 3분기는 투자조합과 운용투자 수익·비용이 각각 총 2,638.90 감소. 영업이익 동일.
파라택시스코리아 미확정 060 반기에서 역산한 1분기 수익 398.26 증가, 비용 478.04 증가. 양쪽이 달라 단순 상계로 설명 불가.
컴투스엔 범위 09641 합병 후 기준과 회계상 역취득자 위지윅스튜디오를 명시. 반기와 보고 주체의 연속성에 유의.
나우IB 표시 092492 비지배지분부채 금융비용 638,496,015원과 차액 크기 일치. 수익·비용 동시 감소, 영업이익 동일.
바이브컴퍼니 정정 03117 8월 14일 정정으로 지배력 상실 시점까지 손익 추가 반영. 정정 전 1288행 2,945.07이 한경과 일치.
캐리 미확정 090 상반기 수익과 매출총이익 각 196 감소. 원가 불변. 당기 차액과 중단영업의 직접 연결 미확인.
현대무벡스 중단 097577 종속기업 관련 자산·부채와 손익을 매각예정 및 중단영업으로 분류.
한울반도체 중단 0918557 중단영업 손익 행이 있고 주석 매출 7,125,527천 원과 차액 대응.
아티스트컴퍼니 중단 0916035 플랫폼 서비스와 빅데이터 분석 사업의 손익을 중단영업으로 표시.
스톤브릿지벤처스 표시 060 반기 영업수익·영업비용이 각각 999.72 감소. 비용 쪽 지분법손실 감소와 일치하고 영업이익 동일.
포커스에이아이 정정 03117 8월 14일 정정으로 부산디지털자산거래소를 종속기업에서 관계기업으로 소급 변경. 1분기 정정 전 612행 참조.
씨유테크 중단 061607 반기 매출에서 중단사업 관련 매출을 제외했다고 명시.""".splitlines()
out=[]
md=[]
counts=collections.Counter()
def fmt(n):return f'{n/1e6:,.2f}'
for i,(r,note) in enumerate(zip(rows,notes,strict=True)):
 name,kind,ref,reason=note.split(' ',3)
 assert r['회사']==name
 c=r['종목코드']
 def link(m,line,label):
  f=filings[c,'2026.'+m]
  return f"[{label}](../../data/dart_xml_20261212/main/{c}/{f['receipt']}.xml#L{line})"
 # The first consolidated filing follows standalone filings for this issuer.
 old=dict(r,공시범위='별도') if name=='우양피앤엘' else r
 a,q,b=[rev(old,k) for k in ('FQA','HYQ','HYA')]
 t,u=[rev(r,k) for k in ('TQA','TQQ')]
 assert (t[4],u[4])==(int(r['공시누적원']),int(r['공시3분기원']))
 assert filings[c,'2026.09']['receipt']==r['접수번호']
 # Reviewed H1 rows in the archived XML, in won. Diagnostic use only.
 if b is None:
  k={'동화기업':6516,'육일씨엔에쓰':6238,'포커스에이아이':6206}[name]
  ls=dict(lines(i,'06'))
  assert ls[k] in ('수익','매출액') and ls[k-10]=='3개월' and ls[k-9]=='누적' and ls[k-34]=='(단위:원)'
  q,b=[[None]*4+[int(ls[j].replace(',','')),'원',k] for j in (k+1,k+2)]
 h1,h2,h3=[int(r[f'한경{j}분기원']) for j in (1,2,3)]
 gaps=[a[4]-h1,q[4]-h2,b[4]-q[4]-a[4],t[4]-u[4]-b[4],u[4]-h3]
 assert sum(gaps)==int(r['차이원'])
 labels=['1분기','2분기','반기 역산','3분기 역산','3분기']
 which=' · '.join(f'{l} {fmt(x)}' for l,x in zip(labels,gaps) if abs(x)>5000)
 counts[tuple(j for j,x in enumerate(gaps) if abs(x)>5000)]+=1
 m=ref[:2]
 line=int(ref[2:]) or {'03':a,'06':b,'09':t}[m][6]
 if kind=='지분법':
  line=next(x[6] for x in facts(r,'TQA') if x[3].startswith('지분법이익'))
 if name=='케이바이오랩스':line=rev(dict(r,공시범위='연결'),'FQA')[6]
 links=' '.join(link(mo,x[6],l) for mo,x,l in [('03',a,'1Q'),('06',b,'반기'),('09',t,'3Q')])
 rate=float(r['절대오차율퍼센트'])
 md.append(f"|{name} {links}|{fmt(t[4])}|{fmt(h1+h2+h3)}|{fmt(sum(gaps))} ({rate:.2f}%)|{which}|{link(m,line,kind)} · {reason}|")
 out.append({**r,'근거유형':kind,'판독':reason,'과거범위':old['공시범위'],'공시1분기원':a[4],'공시2분기원':q[4],'공시반기원':b[4],**{l+'차액원':x for l,x in zip(labels,gaps)},'근거':link(m,line,kind),'원문':links})
print(counts,collections.Counter(x['근거유형'] for x in out))
with (dest/'period_gaps_42.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.DictWriter(fp,fieldnames=out[0])
 w.writeheader()
 w.writerows(out)

report=Path('../../docs/evaluation/q3-outliers-42.md')
before,after=report.read_text(encoding='utf8').split('|---|---:|---:|---:|---|---|\n')
_,tail=after.split('\n\n## 1차 사업부 표 선택과 유출 점검')
report.write_text(before+'|---|---:|---:|---:|---|---|\n'+'\n'.join(md)+'\n\n## 1차 사업부 표 선택과 유출 점검'+tail,encoding='utf8')

from epic_scan import D, read, compact, amount
import json, re, collections, csv
data=json.loads((D/'scan.json').read_text('utf8'))
firms=read('current_companies.csv')
segments=read('current_segments.csv')
single={t['종목코드'] for t in segments if t['사업부']=='단일부문'}
def display(i):
 a=firms[i];return data[a['종목코드']]
def num(v):
 try:return amount(v)
 except (ValueError,ArithmeticError):return None
def valid(n):
 return 0<len(n)<48 and re.search('[가-힣A-Za-z]',n) and not re.search(r'비율|3개월|당분기|분기말|누적|계속영업|^수익$|^매출액$|^영업수익$|전분기|이익|지분법|수주|원가|거래처|^계$|^소계|합계|매출총|영업손|^조정|연결조정|내부거래|부문간|제거|중요한조정|^당기|영업비용|^보고부문$|^영업부문$',compact(n))
def hit(t,names,vs,refs,label,target,adj=0):
 if len(set(map(compact,names)))!=len(names) or len(names)<2 or not all(map(valid,names)) or sum(v>0 for v in vs)<2:return
 gap=sum(vs)+adj-target
 if abs(gap)*2>t['u']:return
 return {'table':t['k'],'kind':label,'names':names,'values':vs,'refs':refs,'adjust':adj,'gap':gap}
def tagged(t,target):
 g=t['g'];groups=collections.defaultdict(dict)
 for y,items in t['r']:
  for cell,x,val,ac,ctx in items:
   if not re.search('SegmentsAxis|SegmentConsolidationItemsAxis|ProductsAndServices|Disaggregation|ServicesAxis|ProductsAxis|TypesOfGoods|TypeOfProduct|TypesOfRevenue|BusinessSegments',ctx):continue
   if re.search('Proportion|Percentage|Ratio|Cost|IncomeLoss|Expenses|OfRevenueFromExternalCustomersAttributed|RevenueFromGovernmentGrants|Depreciation',ac):continue
   for orient,idx in [('행',y),('열',x)]:
    groups[orient,idx,ac][cell]=(x,y,val,ctx)
 for (o,idx,ac),cells in groups.items():
  if len(cells)<2:continue
  hor=o=='행'
  pts=[(x if hor else y,y if hor else x,v,ctx) for x,y,v,ctx in cells.values()]
  grid=g if hor else list(zip(*g))
  j=min(p[0] for p in pts)
  if idx>=len(grid) or not j:continue
  desc=compact(' '.join(n for n in grid[idx][:j] if num(n)==None))
  if not re.search('매출|수익|외부거래|영업수입',desc) or re.search('원가|비중|이익|손익|비용|특수관계|미수|채권|이자|할인|비율',desc):continue
  for heading in reversed(grid[:idx]):
   if max(p[0] for p in pts)>=len(heading):continue
   names=[];vs=[];refs=[];adj=0
   for cell,(x,y,v,ctx) in zip(cells,pts):
    n=heading[x]
    if re.search('EliminationOfIntersegment|MaterialReconcilingItems|ReconciliationOf|ReconcilingItemsMember',ctx) or re.search('연결조정|제거|중요한조정|부문간거래',compact(n)):
     adj+=v;continue
    names.append(n);vs.append(v);refs.append(cell)
   z=hit(t,names,vs,refs,'주석 '+o+' '+desc[:30],target,adj)
   if z:yield z;break
def business(t,target):
 g=t['g'];u=t['u']
 if not g or '별도기준' in compact(t['p']) or not re.search('매출|영업수익',str(g[:4])):return
 for h,row in enumerate(g[:4]):
  for col,title in enumerate(row):
   if not re.search('제.*기|2026|당분기|매출액|매출금액',compact(title)) or re.search('비중|전분기',title) or not col:continue
   for x in range(col):
    names=[];vs=[];ref=[];adj=0
    for i,r in enumerate(g[h+1:],h+1):
     if len(r)<=col:continue
     v=num(re.sub(r'(?<=\d)\s*\([0-9., %]+\)$','',r[col].strip()))
     if v is None:continue
     v=int(v*u);n=r[x]
     if re.search('합계|소계|^계$|총계',compact(n)):continue
     if re.search('제거|조정|내부거래',compact(n)):adj+=v;continue
     names.append(n);vs.append(v);ref.append(f'grid{i+1}:{col+1}')
    if len(names)>len(set(names)) and re.search('부문|구분|품목',compact(row[x])):
     sums=collections.defaultdict(int);ids=collections.defaultdict(list)
     for name,v,cell in zip(names,vs,ref):
      sums[name]+=v;ids[name].append(cell)
     names=list(sums);vs=list(sums.values());ref=['+'.join(ids[n]) for n in names]
    z=hit(t,names,vs,ref,'본문 '+t['title'][:22],target,adj)
    if z:yield z
def layout(t,target):
 g=t['g'];u=t['u']
 if re.search(r'지역에대한공시|전분기\(단위',compact(t['p'][-35:])):return
 for grid,o in [(g,'행'),(list(zip(*g)),'열')]:
  for i,r in enumerate(grid):
   ix=[j for j,n in enumerate(r)if num(n)!=None]
   if len(ix)<3:continue
   pre=compact(''.join(r[:ix[0]]))
   if not re.search('매출|수익|외부거래',pre) or re.search('원가|영업이익|채권|이자|매출총|비용|영업손익|^내부|보조금',pre):continue
   hdr=grid[:i]
   if any(len(h)<len(r) for h in hdr):continue
   sel=[j for j in ix if not any(compact(h[j]) in ('3개월','전분기','전기')for h in hdr)]
   if not sel or abs(num(r[sel[-1]])*u-target)*2>u:continue
   if o=='열' and '3개월' in pre and '누적' not in pre:continue
   for h in reversed(hdr):
    ns=[];vs=[];refs=[];adj=0
    for j in sel[:-1]:
     val=int(num(r[j])*u)
     title=compact(h[j])
     if re.search('조정|제거|상계|^미배분|내부거래|부문간거래',title) or (val<0 and any(re.search("부문간제거|조정사항",compact(lev[j])) for lev in hdr)):
      adj+=val;continue
     if re.search('합계|소계|^계$|부문계$',title):continue
     ns.append(h[j]);vs.append(val);refs.append(f'grid{i+1}:{j+1}' if o=='행' else f'grid{j+1}:{i+1}')
    z=hit(t,ns,vs,refs,'표구조 '+o+' '+pre[:25],target,adj)
    if z:yield z;break

def candidates(a):
 p=data[a['종목코드']];target=p['main']
 if not target:return []
 result={}
 for t in p['t']:
  for z in ([*tagged(t,target),*layout(t,target)] if t['n'] else business(t,target)):
   text=' '.join(map(compact,z['names']))
   if re.search('^한국 |대한민국|재작성전|회계정책|한시점|기간에걸쳐|시점인식|내수|수출|국내|국외|해외판매|본사소재지|지역부문|제품의판매와|년[0-9]+월|^한국 중국|제조사별',text):continue
   if all(re.fullmatch('제품|재화|용역|제품등|서비스|재화의판매|용역의제공|기타|기타매출|상품|기타매출액|제품매출|제품ㆍ상품매출액|용역ㆍ기타매출|로열티수익|기타.*',compact(n))for n in z['names']):continue
   key=tuple(sorted(zip(map(compact,z['names']),z['values'])))
   result.setdefault(key,z)
 return list(result.values())
import html
from decimal import Decimal
from collections import Counter
from html import escape as esc
unpaired=read("current_unpaired.csv")
# Manual review applies only to the frozen 2026-09 comparison, never to selection.
review={
'CJ대한통운':('기준 확인','T74 총액에서 부문별 내부매출 차감 시 CL·글로벌·건설이 에픽과 일치. 택배는 차감액 0.'),
'한국앤컴퍼니':('범위 검토','축전지 금액은 본문 T7에서 에픽에 근접. 투자사업과 상표권·지분법·용역의 범위 확인 필요.'),
'태광산업':('기준 확인','T425 외부고객 수익 행으로 두 부문 모두 에픽과 근접. 현재는 내부거래 포함.'),
'대한항공':('기준 확인','T139 조정 전 항공운송·호텔·기타가 에픽과 일치. 현재 부문 합은 전사 매출과 일치.'),
'롯데지주':('기준 확인','T903과 T910 분리. 에픽은 T910 조정 전 식품·컴퓨터·기타 금액과 일치.'),
'삼성전자':('표시 정밀도','SDC와 Harman의 누적 차이는 241.46억과 224.13억원. 에픽의 분기값은 천억원 단위라 반올림으로 설명 가능한 범위. 원문 우선.'),
'동원산업':('범위 검토','에픽은 포장소재를 별도 행으로 분리하지 않음. 기타 범위가 달라 보이며 T791 외부행도 존재.'),
'S-Oil':('기준 확인','정유·윤활·석유화학의 부문별 제거 금액을 반영하면 세 행 모두 0.1% 이내.'),
'롯데케미칼':('범위 검토','T117 조정 전, T124 조정 후. 정밀화학·전지소재와 자회사별 집계 차이 추가 확인.'),
'금호석유화학':('범위 검토','코드는 합성고무·수지를 묶고 에픽은 제품군을 세분화. 기타끼리 비교하기 어려움.'),
'SKC':('기준 확인','T155 기타 17,569,719천원에 전체 연결조정 −79,811,584천원을 더하면 에픽 기타에 근접. 조정을 임의로 기타에 배분하지 않음.'),
'한화에어로스페이스':('범위 검토','T796 항공과 항공우주는 다른 행. 에픽 항공우주에 같은 이름을 연결한 기존 비교는 보류.'),
'롯데쇼핑':('기준 확인','에픽의 5개 차이 행이 본문 T10 매출액과 일치. 현재 코드는 외부매출 T588 사용.'),
'SK':('복합 검토','T867 조정 전 값에서 5개 부문 근접. SK스퀘어 및 기타는 지분법·계열사 범위를 별도 확인.'),
'한국가스공사':('기준 확인','T164 조정 전 두 행이 에픽과 근접. 현재 합은 전사 매출과 일치.'),
'LG화학':('기준 확인','T901 에픽은 4개 부문 총매출에 근접. 코드 외부매출 합에 정부보조금 1,445,120백만원을 더하면 전사 매출 일치.'),
'현대로템':('재분류 검토','AD&RH와 EP의 차이가 반대 방향으로 약 156억원씩 상쇄. 분류 시점 및 별칭 확인.'),
'코오롱인더':('복합 검토','산업자재·화학·패션 모두 차이. 전사 누적도 달라 조정액, 중단영업 및 분기 재작성 여부 확인.'),
'한미약품':('범위 검토','에픽은 수출·임가공 등, 원문은 의약품·원료·해외의약품. T59 합계에 가까운 값이 있지만 동등성 미확인.'),
'한국타이어앤테크놀로지':('범위 검토','에픽 타이어는 본문 T8에 근접. 공조를 별도 공시한 T220과 집계 범위 차이 검토.'),
'한국콜마':('복합 검토','T388 표 단위는 천원이나 태그 정밀도와 상이. 표 기준이 전사와 일치. 에픽 패키징은 본문 T8에 근접.'),
'HD건설기계':('범위 검토','에픽 엔진은 T55 매출실적에 근접. 본문·주석의 부품 등 포함 범위 확인.'),
'효성티앤씨':('기준 확인','에픽 섬유는 T130 조정 전 값에 근접. T137 외부매출 우선 유지.'),
'HD현대중공업':('복합 검토','엔진기계와 엔진의 집계 범위 확인 필요. 부문별 내부거래 차감 검산은 통과하지만 에픽과의 차이는 남음.'),
'DL이앤씨':('복합 검토','플랜트 금액 차이. 미배분 및 조정액이 따로 있어 각 부문에 임의 배분 금지.'),
'SK스퀘어':('기준 확인','에픽의 3개 사업부 값은 T79 총영업수익에 근접. T86 외부영업수익과 구분. 전사 영업수익과 지분법손익도 구분 필요.')}
other={
'유한양행':'T43 여러 단계의 품목과 소계가 섞임. 최하위 항목 또는 부문 소계만 분리.',
'세아베스틸지주':'T197 특수강·알루미늄압출·기타 공란. 다른 표의 연결조정 확인.',
'삼양식품':'T35 병합된 매출유형·품목과 소계 구분 필요.',
'현대제철':'T513 지역, T8 제품 및 순매출 조정. 지역과 제품을 구분.',
'신세계':'T80 지역과 사업 단위 혼재. T8 비교연도 금액·비중 분리.',
'코스모화학':'T7 일부 매출 범위. 법인별 표를 전사와 직접 비교하지 않음.',
'POSCO홀딩스':'T498은 수익 인식 시점. 사업부 합계와 조정표 별도 연결 필요.',
'LS':'T222 다단 부문·회사 합계 구분. T10 회사별 매출의 연결조정 확인.',
'녹십자':'T573 상품·제품·용역 구분. T7 금액이 연결 총액과 다름.',
'대한유화':'T107 외부매출과 조정이 부문별 반복. T9 품목 및 기타 중복.',
'OCI홀딩스':'T153과 T160의 부문·조정 열 연결 확인.',
'두산밥캣':'USD천 단위 공시. 이번 원화 기준 실험 제외. 환율 임의 적용 금지.',
'오리온':'T65 영업부문 한 개와 연결조정. T12는 연결범위 일부.',
'SK아이이테크놀로지':'T7 분리막 100%. 내수·수출을 별도 제품으로 세지 않음.',
'OCI':'T162·169의 3개월과 누적, 조정 전후 표 연결 확인.'}
def normalize(s):
 s=compact(s).lower().replace('nandflash','nand').replace('digitalbusinessservice(si/sm)','digitalbusinessservice')
 return re.sub(r'(사업부문|사업부|부문|분야)$','',s)
def money(x):
 return '—' if x in ('',None) else f'{Decimal(x)/1000000:,.6f}'.rstrip('0').rstrip('.')
def export(name,rows):
 with (D/name).open('w',encoding='utf-8-sig',newline='') as file:
  writer=csv.DictWriter(file,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
def analyze():
 summary=[];details=[];diffs=[];blocks=[]
 for a in firms:
  c=a['종목코드'];n=a['기업'];state=a['상태'];co=data[c];risk=a['기준점검']
  xs=[r for r in segments if r['종목코드']==c];bad=[r for r in xs if r['판정']=='0.1% 초과']
  ep={r['에픽사업부']:r['에픽누적'] for r in [*xs,*unpaired] if r['종목코드']==c and r['에픽사업부']}
  g='미확정' if state=='추출 미확정' else '단일부문' if c in single else '복수부문'
  z=candidates(a) if g!='복수부문' else []
  if bad:cat,msg=review[n]
  elif state=='9월 자료 없음' or (not co['main'] and n!='두산밥캣'):
   cat='금융업 별도';msg='에픽 9월 열 없음. 은행·보험·증권의 계정 정의를 분리하고 순이자손익을 일반 매출과 구분.'
  elif g=='미확정':
   cat='추가 후보' if z else '검산 실패'
   msg=other.get(n,a['비고'])
  elif g=='단일부문':
   cat='세부 후보' if z else '세부 미확정'
   msg='영업부문은 단일로 유지. 제품·서비스 분해 가능성은 별도 검토.' if z else '이번 규칙에서 유효한 분해를 확인하지 못함. 단일부문 유지.'
  elif state=='부문 대응 없음':
   cat='분류 불일치';msg='두 출처의 명칭, 집계 단위 또는 비교 가능 범위가 다름. 금액 오차를 계산하지 않음.'
  else:cat=state;msg=a['비고'] or '대응된 부문만 허용오차 이내. 전체 범위·외부매출 여부는 별도 판단.'
  if n=='기아':msg='에픽에는 지역·공장별 매출. 단일부문을 지역으로 나누지 않음.'
  if n in ('이수페타시스','한국항공우주'):msg='에픽 별도 기준 행은 연결 대조에서 제외.'
  if risk:msg+=' / '+risk+' ('+('외부매출 우선 선택 재검토' if '통과' in risk else '자동 차감 보류')+')'
  meta={'종목코드':c,'기업':n,'접수번호':a['접수번호']}
  original=' · '.join(r['사업부'] for r in xs)
  for r in bad:
   diffs.append({**meta,'부문':r['사업부'],'에픽명':r['에픽사업부'],'코드원':r['코드누적'],'에픽원':r['에픽누적'],'차액원':r['차액'],'원문셀':r['원문셀'],'구분':cat,'기업별 근거':msg})
  sub=[];best=0;namesets=set();full=[]
  for j,u in enumerate(z,1):
   hits=0;parts=[]
   for key,val,ref in zip(u['names'],u['values'],u['refs']):
    matched=[(k,int(v))for k,v in ep.items() if v and normalize(k)==normalize(key)]
    en,ev=matched[0] if len(matched)==1 else ('',None)
    ok=ev!=None and abs(val-ev)*1000<=abs(ev)
    hits+=int(ok)
    parts.append(esc(key)+' '+money(val)+(' ✓' if ok else ''))
    details.append({**meta,'후보번호':j,'표번호':u['table'],'방식':u['kind'],'위치':ref,'항목':key,'금액원':val,'표조정원_후보당1회':u['adjust'],'연결기준원':co['main'],'합계차이원':u['gap'],'에픽명':en,'에픽원':ev,'대조':'근접' if ok else '차이' if ev!=None else '미대응'})
   if hits==len(u['names'])==len(set(map(normalize,u['names'])))==len(ep):
    full.append(str(j))
   namesets.add(tuple(sorted(u['values'])));best=max(hits,best)
   sub.append(f"<li>T{u['table']} {esc(u['kind'])} 　{' · '.join(parts)}　조정 {money(u['adjust'])}</li>")
  summary.append({**meta,'기존':state,'그룹':g,'판정':cat,'근거':msg,'기존코드부문':original,'에픽구분':' · '.join(ep),'기존차이수':len(bad),'추가후보수':len(z),'금액조합수':len(namesets),'한후보최대근접행':best,'에픽전행근접후보':','.join(full),'기준점검':risk})
  lines=''.join(f"<li>{esc(r['사업부'])} {money(r['코드누적'])}　↔　{esc(r['에픽사업부'])} {money(r['에픽누적'])}　차액 {money(r['차액'])}</li>"for r in bad)
  if full:msg+=' / 에픽 전 행과 근접한 후보 번호 '+', '.join(full)
  blocks.append(f"""<details data-full="{int(bool(full))}" data-group="{g}" data-category="{cat}" data-flag="{int('통과' in risk)}"><summary><b>{esc(n)} · {c}</b> <span>{cat}</span> <span>{len(bad)}행 차이 / 추가 후보 {len(z)}개</span></summary><article>{esc(msg)}<p>기존　{esc(original) or '미확정'}<br>에픽　{esc(' · '.join(ep)) or '비교 대상 없음'}</p><ul>{lines}</ul><ol>{''.join(sub)}</ol><a href="../../../../../data/legacy_input/{a['접수번호']}/{a['접수번호']}.xml">원문 XML</a>　<a href="../../epic_excel/{c}.xlsx">에픽 엑셀</a></article></details>""")
 assert len(summary)==200 and len(diffs)==57 and len(review)==26
 for group in ['미확정','단일부문','복수부문']:
  subset=[a for a in summary if a['그룹']==group]
  print(group,len(subset),Counter(min(a['추가후보수'],2) for a in subset),Counter(min(a['금액조합수'],2) for a in subset),sum(a['한후보최대근접행']>=2 for a in subset))
 print(Counter(a['판정'] for a in summary))
 export('causes200.csv',summary);export('diff57.csv',diffs);export('additional_candidates.csv',details)
 return blocks,summary
def render():
 blocks,rows=analyze()
 options=''.join('<option>'+k+'</option>' for k in sorted(set(r['판정'] for r in rows)))
 page="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>코스피200 매출 검증</title>
<style>body{margin:3% auto;width:94%;max-width:1200px;background:#f5f7fa;color:#163046;font:15px/1.7 'Malgun Gothic',sans-serif}nav{background:#143a51;padding:12px;position:sticky;top:0;color:white}select,input{font:inherit;padding:5px;border:0;margin:4px;max-width:100%}details{background:white;border-bottom:1px solid #d3dee4}summary{padding:11px;cursor:pointer;display:flex;flex-wrap:wrap}summary>*{flex:1;min-width:170px}summary b:before{content:'+　'}details[open] b:before{content:'−　'}article{border-top:1px solid #eee;padding:18px}aside{background:#e0edf1;padding:14px;margin:15px 0}a,span{color:#086b6b}li{margin:7px 0}</style>
<h1>사업부 매출 검증 · 2026년 9월 누적</h1>
<a href="index.html">기존 금액 비교</a>　<a href="causes200.csv">200개사 진단</a>　<a href="diff57.csv">차이 57행</a>　<a href="additional_candidates.csv">추가 후보와 셀</a>
<aside>금액은 백만원, CSV는 원입니다. 현재 코드로 125개사 추출, 75개사 미확정입니다. 비교 가능한 69개사 중 26개사에서 차이가 났습니다. <b>기준 확인</b>은 차이를 설명하는 다른 표나 조정액이 확인된 경우입니다. 값이 다르다는 사실만으로 오류로 보지 않습니다.</aside>
<p>추가 실험은 기존 미확정 75개사 및 단일부문 30개사에만 적용했습니다. 숫자 합과 조정액이 연결 누적 매출의 표시 단위 절반 이내인 후보입니다. 이름·제품·법인·매출유형이 섞일 수 있고, 같은 표의 다른 이름 열도 별도 후보입니다. 서로 다른 후보는 더하지 않습니다. ✓ 표시는 이름을 정규화한 개별 행이 에픽 누적과 0.1% 이내인 경우입니다. 동일 표본을 보며 개발했으므로 독립적인 정확도 점수가 아닙니다.</p>
<nav><select id="sel"><option value="">전체 판정</option>"""+options+"""</select><select id="grp"><option value="">전체 그룹</option><option>미확정</option><option>단일부문</option><option>복수부문</option></select><label><input type="checkbox" id="risk">외부매출 재검토</label><label><input id="allmatch" type="checkbox">추가 후보 전 행 근접</label><input id="q" placeholder="기업명 · 코드 · 제품 검색"> <b id="count"></b></nav>"""+''.join(blocks)+"""<script>const get=id=>document.getElementById(id);
function show(){let n=0;for(const d of document.querySelectorAll('details')){d.hidden=(get(\'allmatch\').checked&&d.dataset.full!==\'1\')||(get('risk').checked&&d.dataset.flag!=='1')||(get('sel').value&&d.dataset.category!==get('sel').value)||(get('grp').value&&d.dataset.group!==get('grp').value)||!d.textContent.toLowerCase().includes(get('q').value.trim().toLowerCase());if(!d.hidden)n++}get('count').textContent=n+'개사'}document.addEventListener('input',show);show()</script></html>"""
 (D/'diagnosis.html').write_text(page,encoding='utf8')
if __name__=='__main__':render()


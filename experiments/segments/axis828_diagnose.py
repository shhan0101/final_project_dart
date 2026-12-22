"""Disclosure-only follow-up checks. Do not import this case list into extraction."""
from axis828_review import *
def fail(d):
 return any(x['checks'] for x in d['axes'].values()) and not any(x['status']=='통과' for x in d['axes'].values())
# Post-run audit only. No input from this list is used by the extraction.
proof={
'002350':('계정 범위','T450:R4C2,3,4,5 T443:R3C2','리스·임대 매출 54,459,192천원은 고객계약수익과 별도다.'),
'004800':('계정 범위','T670:R26C5 T670:R26C6','공시 소계에 주석의 지분법이익 274,431백만원과 운용리스수익 30,517백만원을 더했다. 개별 행 합과 표시 소계도 1백만원 차이 난다.'),
'006650':('소계 중복','T106:R5C4,7,10,13','조정 후 4개 부문을 더했다. C16은 같은 행의 전체 합계인데 이전 집계에 다시 포함됐다.'),
'010060':('조정 누락','T152:R9C7,13,19,25,31 T159:R6C13','다른 표의 조정 −88,348,288천원 반영. T159 R6C7의 조정 전 합계와 대조했다.'),
'011790':('조정 누락','T147:R7C2,3,4,5,7,8,9,10,16','부문별 제거액 C7~10과 회사 확장 멤버의 연결조정 C16이 함께 필요하다.'),
'012750':('소계 중복','T322:R4C3,5,7,11','C9는 C3·C5·C7의 소계다. C9를 빼고 내부거래 C11을 한 번 반영했다.'),
'030210':('조정 누락','T974:R7C3,5,7,9,11 T967:R5C5','T967 R5C3에서 부문 합계를 확인하고 제거액 −85,918백만원을 반영했다.'),
'180640':('소계 중복','T139:R6C4,7,10,13','조정 후 4개 부문만 사용했다. C16은 합계다. 제품 쪽 T502도 구성과 합계를 중복 집계했다.'),
'192080':('계정 범위','T271:R5C3,5,7 T285:R5C3','고객계약수익 밖의 영업수익 75,506,291,227원을 확인했다.'),
'267250':('계정 범위','T907:R2C3 T907:R3C3 T907:R4C3 T907:R5C3 T907:R6C3 T907:R7C3 T907:R8C3 T900:R5C3 T900:R6C3','고객계약수익에 지분법손익 7,281백만원과 위험회피손익 −1,148,362백만원을 반영한다.'),
'456040':('조정 누락','T161:R9C7,13,19,25 T218:R2C3','T218 R2C2의 부문 합계를 대조하고 연결조정 −45,216,072천원을 반영했다.'),
'006280':('조정 누락','T208:R7C3,5,7 T215:R4C5','T215 R4C3에서 부문 합계를 확인하고 조정 −136,831백만원을 반영했다. 제품 축은 기존 통과.'),
'017960':('소계 중복','T614:R6C2,3,4,6','C5 계속영업 합계가 구성과 함께 들어갔다. 중단영업 C6은 0이다. 제품 축은 기존 통과.')}
assert set(proof)=={c for c,d in DATA.items() if fail(d) or d['axes'][SEG]['status']=='검토'}
result=[]
from axis828_reread import won
for code,(why,formula,note) in proof.items():
 d=DATA[code];p=ROOT/code/(d['receipt']+'.xml')
 assert digest(p)==d['sha']
 s=p.read_text(encoding='utf-8-sig')
 tables=list(re.finditer(r'<TABLE .*?</TABLE>',s,re.S))
 total=0;trace=[];unit=0
 for spec in formula.split():
  tid,rc=spec.split(':');row,cols=rc.split('C')
  t=Grid(tables[int(tid[1:])-1],s)
  for col in cols.split(','):
   k=row+'C'+col;v=t.cells[k];meta=t.meta[k]
   assert meta['ACONTEXT'].startswith('CFY2026dTQA')
   if '백만원' in v:
    amounts=[int(z.replace(',',''))*10**6 for z in re.findall(r'([0-9,]+)백만원',v)]
    assert len(amounts)==2
    num=sum(amounts)
   else:num=won(v,t.unit)
   total+=num;unit=max(unit,SCALE[t.unit])
   trace.append((tid,k,num,meta['ACODE'],meta['ACONTEXT'],t.line))
 diff=total-d['st']['TQA']
 print(d['name'],why,total,diff,unit)
 assert abs(diff)*2<=len(trace)*unit
 result.append(dict(name=d['name'],code=code,receipt=d['receipt'],why=why,formula=formula,note=note,bridge=trace,net=total,diff=diff,target=d['st']['TQA'],failed=fail(d)))
(DEST/'diagnosis.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')

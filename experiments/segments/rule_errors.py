from epic_diagnosis import *
from epic_rules_v2 import pair,reason
m=read('../rule_v2/matches.csv')
s=read('../rule_v2/summary.csv')
bad=[t for t in m if t['금액판정']=='0.1% 초과']
def near(v,b):return abs(v-b)*1000<=abs(b)
from epic_rules_v2 import export
from collections import Counter
def explain(t):
 n=t['기업']; k=t['공시명']
 gross={'하이트진로':'T189 외부거래와 수익','오리온홀딩스':'T99 기타 수익과 부문간 매출','케이씨씨':'T773 외부매출액과 매출액','대한항공':'T139 수익과 조정','롯데지주':'T903 및 T910 조정 전후','케이티앤지':'T99 외부고객 수익과 총부문수익','한국가스공사':'T164 수익과 제거액','LG화학':'T901 부문간 수익 차감 전후','효성티앤씨':'T130 및 T137 조정 전후','효성중공업':'T139 총매출액과 외부매출액','SK스퀘어':'T79 및 T86 총영업수익과 외부영업수익'}
 if n=='동원산업' and k!='기타부문':gross[n]='T791 외부매출 행과 총매출 행'
 if n=='HD현대중공업' and k=='조선':gross[n]='T645 제거 반영 전후'
 if n=='SK' and k not in ('SK스퀘어','기타부문'):gross[n]='T867 조정 전 계열사 금액'
 if n in gross:return '총액·외부 기준 차이',gross[n]+' 대조. 에픽은 조정 전 금액에 근접.'
 if n=='동원시스템즈':return '총액·외부 기준 차이','T24 총액에서 연결조정 48,408백만원 차감. 에픽은 T43 포장 품목 합과 기타 합에 근접.'
 if n=='동원산업':return '집계 범위','T791 포장소재 1,191,541 + 기타 549,654 = 에픽 기타 1,741,195백만원. 총매출 기준.'
 if n=='아세아':return '계층 오매칭','T10 품목과 사업부문 소계 혼동. 품목 기타를 부문 간 합산. 에픽은 상위 소계에 근접.'
 if n=='BGF리테일':return '계층 오매칭','T50 광고/택배/전자상거래 하위 기타 5,989백만원이 전체 기타부문에 연결됨.'
 if n=='삼성전자':return '표시 정밀도 추정','에픽 분기 표시 단위 1천억원. 누적 차이가 분기 반올림 가능 범위 안에 있음.'
 if n=='SKC':return '집계 범위','기타에서 전사 조정액을 차감하면 에픽과 근접. 배분 근거는 미확인.'
 if n=='한국콜마' and k=='패키징':return '다른 공시 표','T8 주요 제품·서비스 패키징과 에픽이 근접. 주석 T388과 차이.'
 alt={'롯데쇼핑':'T10 주요 제품 매출액','한국앤컴퍼니':'T7 차량용 배터리 등','한국카본':'T616 영업수익','에스디바이오센서':'T6 분자진단 제품','한국타이어앤테크놀로지':'T8 타이어 제품','HD건설기계':'T55 엔진 제품·상품·서비스'}
 if n in alt:return '다른 공시 표',alt[n]+' 값에 에픽이 근접. 범위 동일성은 미확인.'
 if n=='한미약품':return '집계 범위','에픽 의약품은 T59 내수 합계와 동일. 주석 의약품과 분류 축 확인 필요.'
 if n=='현대로템':return '원인 미확정','방산·플랜트 두 행 차이가 반대 방향으로 상쇄. 분류 시점 확인 필요.'
 if n=='한화시스템':return '원인 미확정','T735 기타에서 연결조정을 빼도 차이가 남음.'
 if n=='SK':return '원인 미확정','T867 지분법이익 포함 공시. 계열사 기준과 에픽의 분류 범위 추가 확인.'
 return '원인 미확정',review[n][1]
out=[]
for t in bad:
 kind,why=explain(t)
 out.append(dict(**t,분류=kind,근거=why))
assert len(out)==74 and len({a['기업'] for a in out})==33
export('differences74.csv',out)
print(Counter(x['분류']for x in out))
print([(t['기업'],t['공시명'])for t in out if t['분류']=='원인 미확정'])
print(Counter((r['상태'],bool(r['기존원']) and near(int(r['기존원']),int(r['에픽원'])))for r in out))

from html import escape
from epic_rules_v2 import OUT
page=['''<!doctype html><html lang="ko"><meta charset="utf-8"><title>2026.09 매출 차이 74행</title><style>body{background:#f2f5f8;color:#16364a;font:15px/1.6 Malgun Gothic,sans-serif;width:94%;margin:2% auto}summary{cursor:pointer;font-size:18px;font-weight:bold}details{margin-bottom:12px;padding:15px;background:white}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:9px;text-align:left;border-bottom:1px solid #dde6eb}td:nth-child(3),td:nth-child(4){text-align:right;white-space:nowrap}a{color:#09676a}td:last-child{width:42%}</style><h1>매출 차이 33개사 · 74개 행</h1>2026년 1~9월 누적, 단위 백만원. 에픽과 0.1% 초과 차이가 난 행마다 주된 이유 하나를 표시했습니다. 금액이 비슷한 공시 표가 있어도 에픽의 산출 방식은 확정할 수 없습니다. <a href="index.html">전체 결과</a> · <a href="differences74.csv">원 단위 CSV</a><p>기존 추출 54행 · 신규 후보 20행</p>''']
for kind,count in Counter(x['분류'] for x in out).most_common():
 page.append(f'<details open><summary>{kind} · {count}행</summary><table><tr><th>기업</th><th>공시 ↔ 에픽</th><th>규칙</th><th>에픽</th><th>근거</th></tr>')
 for x in out:
  if x['분류']==kind:
   page.append(f"""<tr><td><a href="../../../../../data/legacy_input/{x['접수번호']}/{x['접수번호']}.xml">{escape(x['기업'])}</a></td><td>{escape(x['공시명'])} ↔ {escape(x['에픽명'])}</td><td>{money(x['규칙원'])}</td><td><a href="../../epic_excel/{x['종목코드']}.xlsx">{money(x['에픽원'])}</a></td><td>{escape(x['근거'])}</td></tr>""")
 page.append('</table></details>')
(OUT/'differences.html').write_text(''.join(page)+'</html>',encoding='utf8')


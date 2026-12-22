"""Post-run diagnostics only. Never imported by extraction."""
from pipeline_paths import DART_XML
from collections import Counter
import csv
from pathlib import Path
from theme_ledger import read_frozen
import re,hashlib
from table_search50 import Filing,clean,flat,Table
def review(d):
 receipt=re.search(r'rcpNo=(\d+)',d['url'])
 if not receipt:return ['IR']*len(rows(d))
 p=DART_XML/d['c']/(receipt[1]+'.xml')
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=d.get('filing_sha'):return ['원문 보류']*len(rows(d))
 text=p.read_text(encoding='utf-8-sig')
 tabs={'T'+str(i):m[0] for i,m in enumerate(re.finditer('<TABLE .*?</TABLE>',text,re.S),1)}
 secs=Filing(d['c'],receipt[1],extra_revenue=True).sections
 def norm(v):return flat(clean(v)).casefold()
 out=[]
 for r in rows(d):
  if not r['citation']:out.append('인용 없음');continue
  key=r['citation']['source']
  q=norm(r['citation']['quote'])
  doc=tabs.get(key,secs.get(key,['',''])[1])
  if q in norm(doc):out.append('위치 일치')
  elif key in tabs and q in norm(' '.join(Table(int(key[1:]),tabs[key],'','','').grid)):out.append('셀 주소 포함 일치')
  else:out.append('불일치')
 return out

KEY = 'acc2bff54c919716a38c369a58f696513de84eda394db3e32ec23cf8d868bbd8'
ROOT = Path(__file__).resolve().parent
DOC = ROOT.parents[1]/'docs/evaluation'


def rows(d):
    return [r for group in d['themes'].values() for r in group]


def md(v):
    return str(v).replace('|','/').replace('\n',' ')


def main():
    data = read_frozen(ROOT/'results/theme_sealed'/KEY)
    cs = data['companies']
    all_rows = [r for d in cs for r in rows(d)]
    assert len(cs)==len({d['c'] for d in cs})==50
    cols = ['종목코드','회사','사업부','항목','금액원','조정후원','대표','보조','분리','원문셀','인용출처','인용','선정이유','검토사유','보조판단','공시']
    report = []
    cols.append('인용재검사')
    details = []
    for d in cs:
        h = d['hierarchy']
        assert sum(r['adjusted_won'] for r in rows(d))+h['orphan']==h['child_total']
        for r,checked in zip(rows(d),review(d),strict=True):
            cite = r['citation'] or {}
            p = h['items'][r['parent']]
            report.append([d['c'],d['name'],p['name'],r['label'],r['v'],r['adjusted_won'],r['t'],
                ', '.join(r['sub']),r['split'],r['ref'],cite.get('source'),cite.get('quote'),r['why'],
                r['reason'],(r['review'] or {}).get('why'),d['url'],checked])
        details.append(f"### {d['name']} ({d['c']})\n")
        final = h['company_final']
        gap = f"{final['gap']:+,}원" if final['gap'] is not None else '비교 불가'
        details.append(f"[원문]({d['url']}) · {d['scope']} · 최종 차이 {gap} · 전사 미배분 조정 {h['orphan']:,}원 · 탐색 {len(d['searches'])}회\n")
        details.extend(['| 상위 → 최종 항목 | 조정 후 억원 | 대표 / 보조 | 원문 셀 | 근거 및 검토 사유 |','|---|---:|---|---|---|'])
        for r in sorted(rows(d),key=lambda x:-x['adjusted_won']):
            parent=h['items'][r['parent']]['name']
            name=parent+' → '+r['label'] if r['split'] else r['label']
            themes=r['t']+(' / '+', '.join(r['sub']) if r['sub'] else '')
            why=('인용 미확인 · ' if not r['citation'] else '')+(r['reason'] or r['why'])
            details.append(f"| {md(name)} | {r['adjusted_won']/1e8:,.2f} | {themes} | {md(r['ref'])} | {md(why)} |")
        for search in d['searches'][-1:]:
            for i,v in search['failed'].items():
                details.append(f"\n- {md(h['items'][int(i)]['name'])} 분리 보류 — {md(v)}")
        details.append('')
    with (DOC/'run-review-50-rows.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(cols)
        w.writerows(report)
    tags=Counter(r['t'] for r in all_rows)
    print(Counter(row[-1] for row in report))
    failures=Counter(v.split(' · ')[0] for d in cs for s in d['searches'][-1:] for v in s['failed'].values())
    overview=['# 기존 run_review 50개사 분류 결과 분석','',
        f'[고정본](../../experiments/segments/results/theme_sealed/{KEY}/frozen.json) · [189행 원 단위 CSV](run-review-50-rows.csv) · [재현 코드](../../experiments/segments/report_review50.py)','',
        '2026년 1~9월 개발 표본의 기존 모델 응답을 분석했다. 새 표 선정·귀속 노드를 적용하기 전 결과다. 한경 자료와 대조하지 않았으며 테마 정답률은 측정하지 않았다.','',
        '## 결론','',
        '전사 검산은 48개사에서 일치했다. 한독은 별도 기준 사업별 금액과 연결 전사액의 범위가 달랐고, 맥쿼리인프라는 공식 IR만 있어 두 곳은 비교 불가다. 14개사는 전사 조정액의 부문 귀속이 남아 있다. 아래 조정 후 금액에도 이 미배분액은 포함되지 않는다.','',
        '```text','50개사 · 상위 176행',' ├─ 130행  세부 탐색 미실시',' └─  46행  25개사에서 탐색','      ├─ 44행  상위액 유지','      └─  2행  15개 세부행으로 교체','최종 189행 = 176 − 2 + 15','```','',
        '25개사 중 24개사는 두 번째 탐색까지 실행했다. 탐색 대상의 4.3%만 분해했다. 분리 가능한 공시가 실제로 몇 개인지는 별도 확인이 필요하다. 마지막 시도에서 기록한 첫 거절 사유는 다음과 같다.','',
        *[f"- {k if k!=repr('T7') else '참조한 T7 조회 오류'} {v}건" for k,v in failures.most_common()],'',
        '미제시와 중복은 기존 코드가 한 오류로 기록해 세부 원인을 나눌 수 없다. 두 번 탐색해도 17건이 이 조건에 걸려, 모델에 실제로 보여 준 후보 ID와 원문 셀을 연결하는 작업이 우선이다.','',
        '## 매출을 나눈 두 사례','',
        '- 일진전기 전선은 4개 품목으로 분리했다. 동나선·전력선·전기공사는 전력, 상품 774.64억원은 기타로 남았다. 부모 대비 −100만원이다.',
        '- 혜인 일반판매부문 등은 11개 품목으로 분리했다. 부모 대비 −25만 4천원이다. 물류장비처럼 제품의 사용처와 판매 회사의 산업을 구분해 검토해야 한다.','',
        '## ETF 순도에 영향을 주는 판단','',
        '- 189행 중 58행(30.7%)이 기타다. 28행은 공시 기타로 처리됐고 30행은 모델이 기타를 선택했다. 응답 실패로 강제 기타가 된 행은 없다. 공시 기타 처리에는 부모 이름에 기타가 포함된 경우도 있어 세부행까지 일괄 처리됐는지 점검해야 한다.',
        '- 보조 검토 58행 중 13행에 보조 테마가 채택됐다. 45행은 대표만 유지했다. 이 58행과 기타 58행은 서로 다른 집합이다. 15개 분리행 중 5개도 보조 검토를 거쳐 방식 열만 세면 분리행을 10개로 잘못 센다.',
        '- SK의 SK이노베이션은 에너지/화학이 대표이고 2차전지는 보조다. 해당 행 전체를 두 테마에 더하면 중복된다. 에스원 시큐리티의 대표 기타와 보조 IT/소프트웨어도 별도 금액 근거 없이 IT 매출액을 확정할 수 없다.',
        '- 대표 인용이 저장된 행은 182개다. 체시스, 두산퓨얼셀, 한세엠케이, 맥쿼리인프라, 동화약품 각 1행과 SNT모티브 2행은 인용이 없다. 인용이 있는 행도 인용문이 해당 매출을 뒷받침하는지는 별개다.','',
        '인용문 재검사에서 170행은 해당 공시 표·본문에서 직접 확인했고, 12행은 R행C열 주소까지 포함한 표를 재구성해 일치했다. 나머지는 공시 6행과 공식 IR 1행이다. 원문 문자열 대조는 근거가 존재하는지 확인하는 검사이며 사업 귀속의 타당성을 판정하지 않는다.','',
        '## 기타 분류와 매출 규모','',
        '기타 58행 중 18행이 보조 검토를 거쳤다. 아세아제지·에스원·다이나믹디자인·동방아그로·금호전기는 모든 대표 행이 기타다. 에스원은 보안과 시설관리에 대응하는 분류가 부족하다. 기타를 전부 무관 매출로 취급하면 이들 기업의 실제 사업이 사라진다.','',
        '행별 조정 후 금액의 합계에서 기타는 28.95조원 / 238.78조원(12.1%)이다. SK 에코플랜트 한 행이 약 15.68조원으로 기타의 약 54%다. 단순 행 수보다 이 한 행의 분류가 합산 결과에 미치는 영향이 크다. 기업별 순도와 ETF 보유 비중을 따로 계산해야 한다.','',
        '## 대표 테마 분포','',
        '| 테마 | 행 | 기업 | 보조 검토 행 | 조정 후 행 금액 합계(억원) |','|---|---:|---:|---:|---:|']
    for t,n in tags.most_common():
        group=[r for r in all_rows if r['t']==t]
        overview.append(f"| {t} | {n} | {sum(any(r['t']==t for r in rows(d)) for d in cs)} | {sum(bool(r['review']) for r in group)} | {sum(r['adjusted_won'] for r in group)/1e8:,.2f} |")
    overview+=['','기업 간 연결 범위가 중복될 수 있다. 금액 합계는 표본의 행 규모를 확인하는 용도이며 ETF 비중으로 사용하지 않는다.','',
               '## 50개사별 근거와 마지막 탐색 결과','']
    (DOC/'run-review-50-analysis.md').write_text('\n'.join(overview+details),encoding='utf8')


if __name__=='__main__':
    main()

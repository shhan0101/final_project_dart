"""Plan the 2026Q3 single-theme cohort without inventing revenue rows."""
from pipeline_paths import LEGACY_INPUT
from theme50 import read, segs, Path, csv, collections
from theme50 import json, out, themes, norm
from theme_finance import financial_companies, finance_rule
src = Path('results/supabase_etf_20261214')
financial=financial_companies(src)
reports = {r['code']:r['receipt'] for r in read('results/2026Q3/reports.csv')}
scope = []
fallback=collections.defaultdict(list)
path=Path('results/prior2026/fallback_segments.csv')
if path.exists():
    for f in read(path):
        assert not segs.get(f['company_code']) and f['source_period']<'2026-09'
        fallback[f['company_code']].append(f)
inputs=[]
for row in read(src/'companies.csv'):
    code = row['company_code']
    receipt = reports.get(code,'')
    count = len(segs.get(code,[]))
    missing = row['has_workbook'].lower()=='false' and not count
    present = bool(receipt and LEGACY_INPUT.joinpath( receipt, receipt+'.xml').is_file())
    status = ('에픽 원본 없음' if missing else '사업부 행 없음' if not count
              else '분류 가능' if present else '공시 수집 필요')
    older=fallback.get(code,[])
    if older:status='이전 공시 대체'
    period='2026-09' if count else older[0]['source_period'] if older else ''
    basis='분기' if count else older[0]['period_basis'] if older else ''
    rows=segs.get(code,[]) or older
    cache=out/'single'/(code+'.json')
    saved=json.loads(cache.read_text(encoding='utf8'))['rows'] if count and cache.exists() else []
    if [x['source'] for x in saved]!=rows:saved=[]
    pending=0
    for i,r in enumerate(rows):
        if '기타' in norm(r['segment_name']):
            tag,rule='기타','사업부명에 기타 포함'
        else:
            rule=finance_rule(financial,code,r['segment_name'])
            tag='금융' if rule else saved[i]['themes'][0][0] if saved else ''
        assert not tag or tag in themes
        pending+=int(not tag)
        inputs.append([code,row['company_name'],period,basis,int(bool(older)),r['segment_name'],r['segment_revenue'],r.get('source','EPIC'),r.get('source_path',r.get('id','')),r['source_cell'],r['evidence'],tag,rule or ('기존 단일 매칭' if saved else '')])
    company_tag='금융' if code in financial else '기타' if not rows else ''
    if code in financial:status='금융 고정'
    elif rows and not pending:status='매칭 완료'
    scope.append([code,row['company_name'],count,status,company_tag,len(older),period,basis,financial.get(code,''),pending])
assert len(scope)==len({r[0] for r in scope})==765
with open('results/etf_theme_scope_2026Q3.csv','w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.writer(stream)
    writer.writerow(['company_code','company_name','segment_count','status','company_theme_fallback','fallback_count','source_period','period_basis','finance_rule','pending_rows'])
    writer.writerows(scope)
print(collections.Counter(r[3] for r in scope))
assert len(inputs)==sum(r[2]+r[5] for r in scope)
with open('results/etf_theme_input_2026Q3.csv','w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.writer(stream)
    header='company_code company_name source_period period_basis is_fallback segment_name segment_revenue source source_path source_cell evidence single_theme match_basis'.split()
    writer.writerow(header)
    writer.writerows(inputs)
with open('results/etf_theme_pending_2026Q3.csv','w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.writer(stream)
    writer.writerow(header)
    writer.writerows(r for r in inputs if not r[-2])
print('Pending companies/rows',sum(bool(r[-1]) for r in scope),sum(r[-1] for r in scope))
print(len(inputs),collections.Counter(r[6] for r in scope))

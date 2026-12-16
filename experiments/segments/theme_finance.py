"""Fixed financial themes for the 2026Q3 single-tag cohort."""
from theme50 import read, norm

def financial_companies(src):
    result = {r['company_code']: '금융사 재무 양식(영업수익 또는 보험손익)'
              for r in read(src/'company_financials.csv')
              if r['period'] in ('2026-06','2026-09')
              and (r['operating_revenue'] or r['insurance_result'])}
    result.update({'211050':'보험대리점', '123890':'자산신탁', '034830':'토지신탁',
                   '377300':'전자금융·결제'})
    return result

# Exact names prevent false matches on products such as financial security software.
lines = {norm(v) for v in [
    '금융', '금융업', '금융부문', '금융서비스', '금융사업 매출', '파이낸셜 플랫폼',
    '신기술사업금융', '신기술금융전문회사', '벤처투자', '자산운용사',
    '오토리스 및 할부금융', '미술품담보대출', '결제', '온라인결제 사업부',
    '오프라인결제 사업부', '결제사업부문', '전자결제', '코나머니 수수료 매출',
    '핀테크서비스(구 가상계좌서비스)',
    '시그나이트-라엘 벤처투자조합']}
def finance_rule(companies, code, label):
    if '기타' in norm(label):
        return ''
    if code in companies:
        return companies[code]
    if norm(label) in lines or (code=='023590' and label in ('IB 사업','투자운용','S&T','리테일 총괄')):
        return '금융 사업부 · '+label
    return ''

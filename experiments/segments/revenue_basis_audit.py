"""Read-only Q3 audit of frozen Level 1 amounts. No inference or benchmark input."""
from code765 import root,read
from child_check import SCALES
from collections import Counter
import csv

def test_formula(parts,scale):
    # Validate one consistent convention across the whole table. Keep signed eliminations.
    full=[p for p in parts if p['gross'] and p['internal']]
    if not full:return '대조 열 없음'
    for sign,label in [(-1,'총액 − 내부 원값'),(1,'총액 + 조정 원값')]:
        if all(2*abs(p['gross'][1]+sign*p['internal'][1]-p['amount'])<=3*scale for p in full):
            return label
    return '부호·산식 검토'

def audit(w):
    rows=read(w/'anchor/result.json')
    direct=read(w/'external/strict.json')
    counts=Counter()
    export=w/'revenue_basis_audit.csv'
    with export.open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['기업','종목코드','보고범위','사업부','기준액(원)','매출 근거','총액(원)','내부 원값(원)','사업부 산식','전사 누적(원)','하위탐색 대상합(원)','탐색대상 외 차액(원)','원표 대조합(원)','차액(원)','반올림 한도(원)','합계 검산','검증 경로','공시 셀','접수번호'])
        for code,ps in rows.items():
            report=read(w/'output'/(code+'.json'))
            stmt=report['statement']
            target=stmt.get('TQA')
            b=direct.get(code)
            mode=ps[0]['basis']
            assert all(p['basis']==mode for p in ps)
            assert (b and b['method']==mode) or (not b and mode=='original')
            scale=SCALES[ps[0]['unit']]
            total=sum(p['amount'] for p in ps)
            refs=[k for p in ps for k in p['refs']]
            full=total if b else sum(r['krw'] for r in report['rows'])
            delta=full-target if target is not None else None
            limit=scale*(len(refs) if b else len(report['rows']))//2
            check=('기준 없음' if delta is None else '정확 일치' if not delta else
                   '반올림 범위' if abs(delta)<=limit and abs(delta)*1000<=abs(target) else '차이')
            formula=test_formula(b['parts'],scale) if b else '미판정'
            source={'original':'원표 기준 미분류','external':'외부매출 직접','derived':'내부거래로 역산','net':'순매출 직접 및 내부거래 대조'}[mode]
            if len(set(refs))!=len(refs):route='셀 중복 검토'
            elif check in ['기준 없음','차이']:route='전사 대조 검토'
            elif formula=='부호·산식 검토':route=formula
            elif not b and total!=full:route='탐색 제외 행·조정 검토'
            elif mode=='original':route='매출 기준 추가 확인'
            elif stmt['scope']!='연결':route='별도 기준 분리'
            elif mode=='derived':route='역산 근거 검토'
            else:route='연결 외부 우선 후보'
            counts[mode,route,check]+=1
            if b:assert len(ps)==len(b['parts'])
            for i,p in enumerate(ps):
                raw=b['parts'][i] if b else {}
                if raw:assert (p['parent'],p['amount'])==(raw['name'],raw['amount'])
                def value(k):return raw[k][1] if raw.get(k) else None
                writer.writerow([report['company'],code,stmt['scope'],p['parent'],p['amount'],source,
                     value('gross'),value('internal'),formula,target,total,full-total,full,delta,limit,check,route,
                     ' '.join(p['refs']),report['receipt']])
    print(export)
    print(len(rows),sum(map(len,rows.values())),counts)
if __name__=='__main__':audit(root/'kospi_q3_52s2igp9')

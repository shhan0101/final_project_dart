"""DART-only, company-level view of the selected source and disclosed breakdown."""
from report_period import ACTIVE as PERIOD_SPEC
from hashlib import sha256
from html import escape
from pathlib import Path
import re
from all_table_candidates import TABLES, Table
from detail_pilot import original_bytes,combined_other,residual,other_amount,denominator
from table_search50 import reporting_unit
from detail_limits import parts_limit, source_scale


def table(rows):
    body=[]
    for i,row in enumerate(rows):
        tag='td' if i else 'th'
        body.append('<tr>'+''.join(f'<{tag}>{escape(str(x))}</{tag}>' for x in row)+'</tr>')
    return '<div><table>'+''.join(body)+'</table></div>'


def original(raw,xml):
    if not raw or raw not in xml:
        raise ValueError('원문 불일치')
    start=xml.index(raw)
    t=Table(1,raw,'',xml[max(0,start-1400):start],'')
    unit=reporting_unit(t) or '원문 참조'
    t.grid
    rows={}
    for k,v in t.cells.items():
        y,x=map(int,re.findall(r'\d+',k))
        rows.setdefault(y,[]).append((x,k,v))
    out=[]
    for cells in rows.values():
        line=[]
        for x,k,v in cells:
            attr=t.meta[k]
            spans=''.join(f' {a}="{int(attr[a])}"' for a in ('ROWSPAN','COLSPAN') if a in attr)
            line.append(f'<td title="{k}"{spans}>{escape(v)}</td>')
        out.append('<tr>'+''.join(line)+'</tr>')
    return f'<p>공시 단위 · {escape(unit)}</p><div><table>'+''.join(out)+'</table></div>'


def integrated(result):
    rows=[['사업부','세부 항목','매출액 (원)','상태','표 · 셀']]
    details={(d['parent']['table'],d['parent']['value']):d for d in result['details']}
    total=0
    tolerance=0
    for p in result['parents']:
        d=details.get((p['table'],p['value']))
        if d and d['status'] in ('일치','부분') and d['children']:
            parts=d['children']
            gap=denominator(d)-sum(c['krw'] for c in parts)
            tol=parts_limit(d.get('basis_scale',source_scale(p)),parts)
            if (d['status']=='일치' and abs(gap)>tol) or (d['status']=='부분' and gap<=tol):
                raise ValueError('세부 검산 실패')
            tolerance+=tol if d['status']=='일치' else 0
            status=f"공시 · {d['status']} · 기타 합산 {combined_other(d)/denominator(d):.2%}"
            if d.get('basis')=='net':
                # Preserve the source ledger including its original eliminations.
                total+=p['krw']
                rows.append([p['name'],'사업부 원액',f"{p['krw']:,}",'전사 검산',f"{p['table']} {p['value']}"])
                status+=' · 외부매출 내역 (전사 합산 제외)'
        else:
            parts=[p]
            status='조정' if p['adjustment'] else '사업부 원액 · '+(d['status'] if d else '세부 미확보')
        if d and d.get('retry_error'):
            status+=' · 재탐색 오류'
        for c in parts:
            if c is p or d.get('basis')!='net':
                total+=c['krw']
            refs=', '.join(f"{f['table']} {f['cell']}" for f in c.get('sources',[]))
            rows.append([p['name'],c['name'] if c is not p else '—',f"{c['krw']:,}",status,
                         refs or f"{c['table']} {c['value']}"])
        if d and d['status']=='부분' and d['children']:
            delta=residual(d)
            if d.get('basis')!='net':
                total+=delta
            rows.append([p['name'],'기타 (계산 잔액)',f'{delta:,}','계산 · 검산 제외','채택 기준액 − 공시 세부합'])
    delta=total-result['total']
    if abs(delta-result['gap'])>tolerance:
        raise ValueError('통합 합계 불일치')
    rows.append(['합계','',f'{total:,}','전사 대비 차이',f'{delta:+,}원'])
    return table(rows)


def report(dest,packets,results=None):
    pending=results is None
    page=['''<!doctype html><html lang="ko"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>33개사 매출 검산</title><style>
    body{margin:4% auto;padding:0 3%;max-width:1280px;color:#18334d;font:15px/1.6 system-ui}
    a{color:#006b68}div{overflow:auto}table{border-collapse:collapse;width:100%;white-space:nowrap}
    th,td{border:1px solid #d6e3e9;padding:6px 12px;text-align:right}td:first-child,th:first-child{text-align:left}
    tr:first-child,th{background:#173b54;color:white}tr:nth-child(even){background:#eff6f8}
    section{margin:36px 0;border-top:3px solid #14897f}h3{color:#00746e}
    </style><body><h1>%s · 33개사 매출 검산</h1>'''.replace('%s', PERIOD_SPEC.label)]
    page.append('<p>'+('중간 결과 · 원문 재처리 완료, 에이전트 실행 전' if pending else
                '검산은 공시 금액만 사용합니다. 기타 합산 비율은 공시상 기타와 미확보 차액의 합을 사업부 원액으로 나눈 값입니다. 계산 잔액은 출력에만 반영하며 미확보 사업부는 원액을 유지합니다.')+'</p>')
    page[0]=page[0].replace('33개사',f'{len(packets)}개사')
    summary=[['기업','종목코드','범위','전사매출 (원)','진입 단계','1차 후보 수','선택 항목 합계 − 전사 (원)','상태']]
    sections=[]
    for packet,x in zip(packets,results if not pending else [None]*len(packets),strict=True):
        r=packet['revenue']
        p=packet['payload']
        direct=r['route']=='stage2'
        count=len({o['table'] for o in p['options']+p['amount_options']})
        if x and x['code']!=r['code']:
            raise ValueError('기업 순서 불일치')
        gap=x.get('product_gap',x.get('gap')) if x else r.get('gap')
        status=('2차 분류 대기' if direct else '1차 선택 대기') if pending else x['level']
        if x and x['errors']:
            status+=' · 오류 검토'
        if x and x.get('forced_classification'):
            status+=' · 강제 분류 '+x['forced_table']
        summary.append([r['company'],r['code'],r['scope'],f"{r['total']:,}",'XBRL 직행' if direct else '1차',
                        '—' if direct else count,'—' if gap is None else f'{gap:+,}',status])
        if pending and not direct:
            continue
        xml=original_bytes(r).decode('utf-8-sig')
        raw=x.get('final_raw') if x else next(m[0] for i,m in enumerate(TABLES.finditer(xml),1) if f'T{i}'==r['table'])
        sections.append(f"<section><h2>{escape(r['company'])} · {escape(status)}</h2>")
        sections.append(f"<p>DART 접수번호 {escape(r['receipt'])} · {escape(str(x['final_table'] if x else r['table']))}</p>")
        if raw:
            sections.append('<h3>1 · 선택한 공시 원본표</h3>'+original(raw,xml))
        if pending:
            sections.append('<h3>XBRL 사업부 검산 · 2차 분류 전</h3>'+table([['사업부','금액 (원)','구분','근거']]+[
                [c['name'],f"{c['krw']:,}",'조정' if c['adjustment'] else '사업부',
                 ', '.join(f"{f['table']} {f['cell']}" for f in c['sources'])] for c in r['parents']]))
        elif x['level']=='SEGMENT' and x['parents'] and x['checked']:
            sections.append('<h3>2 · 세부매출 통합표</h3>'+integrated(x))
        elif x.get('product_checked'):
            rows,_,note=x['projection']
            sections.append('<h3>2 · '+escape(note)+'</h3>'+table(
                [['제품·서비스','금액 (원)','원문 셀']]+[[n,f'{v:,}',refs] for n,v,refs,*_ in rows]
                +[['합계',f'{sum(v[1] for v in rows):,}','']]))
        elif x['level'] in ('PRODUCT','SEGMENT_PRODUCT'):
            sections.append('<h3>2 · 공시 세부표 그대로 사용</h3>'+original(raw,xml))
        else:
            sections.append('<p>세부매출 미확정 · 검토 필요</p>')
        sections.append('</section>')
    data=(''.join(page)+table(summary)+''.join(sections)+'</body></html>').encode()
    name='progress' if pending else 'report'
    path=Path(dest)/f'{name}-{sha256(data).hexdigest()}.html'
    path.write_bytes(data)
    print(path)


if __name__=='__main__':
    from batch33_start import one,folder
    dest=folder()
    report(dest,one(dest,'packets'))

"""CJ Q3 pilot. Aggregate D once per segment and company, then compare with T191."""
from cj_cd import source,clean
from collections import defaultdict
from html import escape
import re

def grouped(items):
    groups=defaultdict(list)
    for r in items:
        label=r['회사'].replace('(주)','').split(' 및 연결회사')[0].removesuffix(' 연결실체')
        groups[label].append(r)
    for label,group in groups.items():
        amounts=[r['백만원'] for r in group]
        yield label, None if None in amounts else sum(amounts), sorted({r['D근거셀'].split(':')[0] for r in group if r['백만원'] is not None})

def report(parents):
    _,tables=source()
    def table(i):
        return [clean(r) for r in re.findall(r'<TR\b[^>]*>(.*?)</TR>',tables[i-1][0],re.S)]
    def nums(row):
        return [int(x.replace(',','')) for x in re.findall(r'\d{1,3}(?:,\d{3})+',row)]
    basis=table(191)
    note=table(273)
    assert '누적' in note[1] and note[2].split()[-3]=='매출'
    # T8 membership reviewed for this filing only. Note amounts may already be consolidated.
    extra=[["SCHWAN'S COMPANY"],['PT CHEILJEDANG INDONESIA','CJ (SHENYANG) BIOTECH CO., LTD.','CJ AMERICA INC.','CJ BIO MALAYSIA SDN. BHD.','CJ GLOBAL HOLDINGS LIMITED','CJ EUROPE GMBH'],['CJ LOGISTICS AMERICA, LLC','CJ LOGISTICS ASIA PTE. LTD.'],['스튜디오드래곤','CGI HOLDINGS LIMITED','CJ ENM JAPAN INC','CJ ENM FIFTH SEASON, LLC']]
    def note_value(name):
        hits=[r for r in note[3:] if r.startswith(name)]
        if not hits:return None
        assert len(hits)==1
        value=hits[0].split()[-3]
        return None if value=='-' else int(value.replace(',',''))
    def amount(v):
        return '미확인' if v is None else f'{v:,}'
    summary=body=''
    for i,p in enumerate(parents):
        gross,internal,net=[nums(basis[k])[i] for k in (1,2,3)]
        assert (gross,internal,net)==(p['총매출'],p['내부차감'],p['순매출'])
        rows={n:(v,','.join(refs)) for n,v,refs in grouped(p['items'])}
        for n in extra[i]:rows.setdefault(n,(None,''))
        total=0
        lines=''
        for name,(v,ref) in rows.items():
            display=name
            if name=='CJ제일제당':display+=[' · 식품 부문',' · 소재 부문'][i]
            if name=='CJ대한통운':display+=' · 건설 제외'
            if name=='CJ이엔엠':display='CJ ENM · 커머스 제외'
            if name=='CJ씨지브이':display+=' · IT 및 내부조정 제외'
            status='해당 부문 합산'
            if v is not None:
                total+=v
                if ref in ('T20','T26','T32'):
                    last=table(int(ref[1:]))[-1]
                    assert '합계' in last.replace(' ','') and nums(last)[0]==v
                    status='공시 회사 합계 일치'
            else:
                v=note_value(name)
                ref='T273' if v is not None else 'T8'
                status='중복 가능 · 제외' if v is not None else '금액 미확인 · 제외'
            lines+=f'<tr><th>{escape(display)}</th><td>{amount(v)}</td><td>{ref}</td><td>{status}</td></tr>'
        assert total==p['total']
        title=escape(p['b']['사업부'])
        summary+=f'<tr><th><a href="#co{i}">{title}</a></th><td>{total:,}</td><td>{gross:,}</td><td>{total-gross:+,}</td><td>{net:,}</td><td class="warn">{total-net:+,}</td></tr>'
        body+=f'<h3 id="co{i}">{title}　<a href="/find_CJ.html#{i}-0" target="_blank">공시 근거 ↗</a></h3><table><thead><tr><th>회사 · 해당 사업 범위</th><th>공시 금액</th><th>XML 표</th><th>합산 기준</th></tr></thead><tbody>{lines}<tr class="sum"><th>포함한 회사 소계</th><td>{total:,}</td><td colspan="2">순매출 대비 {total-net:+,}</td></tr></tbody></table>'
    return f'''<main id="companies">
    <h2>사업부별 회사 합산 검산</h2>
    <section>2026년 1~9월 누적 · 백만원　|　차이 = 회사 소계 − 비교 기준　|　사업부명을 누르면 회사 목록으로 이동합니다.</section>
    <table><thead><tr><th>사업부</th><th>회사 소계</th><th>총매출</th><th>총매출 차이</th><th>순매출</th><th>순매출 차이</th></tr></thead><tbody>{summary}</tbody></table>
    <section>기준은 CJ 사업부별 재무정보 T191입니다. 기존 D에서 같은 사업부에 속한 회사별로 한 번만 더했습니다. 여러 사업부에 걸친 회사는 해당 사업 범위만 포함합니다.</section>
    <section>주요 회사 목록 T8과 종속기업 요약 T273도 대조했습니다. 기존 연결 매출과 겹칠 수 있는 금액은 별도 표시했습니다. 차액은 미확정이며 회사별로 배분하지 않았습니다.</section>
    {body}</main>'''

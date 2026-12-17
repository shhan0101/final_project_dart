"""Disclosure-only shortlist. No evaluation inputs. One row per interpretation, not a selection."""
import csv, io, json, re, sys
from pathlib import Path
from hashlib import sha256

OUT=Path(__file__).resolve().parent/'results/all_table_candidates'
FIELDS=['시장','종목코드','회사','접수번호','공시범위','전사누적원','표','출처','축','고정차원',
        '계정또는헤더','추출방식','단위','합계셀','구성합계원','차이원','검산','단서','분류','구성원문셀과금액원','표주변']
NONSEG=re.compile(r'^(?:내수|수출|국내|해외|국외|한국|미국|중국|일본|아시아|유럽|본사소재지국가|지역|한시점|기간에걸쳐|고객[ABC])(?:매출|부문|지역)?$|주식회사|㈜|\(주\)|종속기업|종속회사')
GENERIC=re.compile(r'^(?:제품|상품|기타|용역|서비스|임대|재화|수수료|공사)(?:매출액?|수익)?$')
def review(g):
    if g['gap'] is None:
        return '전사액 미검산'
    if g['kind']!='사업부 단서':
        return g['kind']
    names=[re.sub(r'\s','',r['name']) for r in g['rows'] if not r['adj'] and r['won']>0]
    if len(set(names))<2 or all(GENERIC.search(n) for n in names) or any(NONSEG.search(n) for n in names):
        return '명칭 확인'
    hint=g['concept']
    if g['source']=='XML':
        if hint in ('법인별','수익원 구분','품목·수익유형') or g['method'] in ('품목 열','제품군 열','매출유형 열','세부 항목','품목별 소계'):
            return '다른 분류 단서'
        if hint!='사업부' and not re.search('매출|영업수익|외부고객|^수익$',hint):
            return '계정 확인'
    elif not g['basis'] and not re.search('Revenue|Sales|Turnover',hint,re.I):
        return '계정 확인'
    if g['status']!='표시단위 이내':
        return '근사 합계'
    return '우선 검토'

def export(key):
    if not re.fullmatch('[0-9a-f]{64}',key):
        raise ValueError(key)
    dest=OUT/key
    raw=(dest/'filings.jsonl').read_bytes()
    if sha256(raw).hexdigest()!=key:
        raise ValueError('원본 해시')
    buf=io.StringIO(newline='')
    writer=csv.writer(buf)
    writer.writerow(FIELDS+['공시기간'])
    for line in raw.splitlines():
        r=json.loads(line)
        st=r['statement']
        target=st.get('TQA')
        seen=set()
        for g in r['candidates']:
            rows=g['rows']
            assert sum(x['won'] for x in rows)==g['amount']
            assert len(set(x['cell'] for x in rows))==len(rows)
            if g['gap'] is not None:
                if not target:
                    continue
                assert g['amount']-target==g['gap']
            reason=review(g)
            identity=(g['table'],g['source'],reason,tuple(sorted((x['cell'],x['won'],re.sub(r'\s','',x['name'])) for x in rows)))
            if identity in seen:
                continue
            seen.add(identity)
            amounts=' | '.join(f"{x['cell']} {x['name']} {x['won']}" for x in rows)
            data=[r['market'],r['code'],r['name'],r['receipt'],st.get('scope'),target,
                  g['table'],g['source'],g['axis'],json.dumps(g['fixed']),g['concept'],g['method'],
                  g['unit'],g['anchor'],g['amount'],g['gap'],g['status'],g['kind'],reason,amounts,g['context'],'CFY2026dTQA' if target else '']
            writer.writerow(["'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v for v in data])
    data=buf.getvalue().encode('utf-8-sig')
    digest=sha256(data).hexdigest()
    path=dest/(digest+'.csv')
    if not path.exists():
        path.write_bytes(data)
    assert path.read_bytes()==data
    print(digest)
    return digest

if __name__=='__main__':
    export(sys.argv[1])

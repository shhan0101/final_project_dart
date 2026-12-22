"""Separate the two stages for review. No inputs from past classifications."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import csv,json,re,sys
from theme_ledger import read_frozen

ROOT=Path(__file__).resolve().parent/'results'
AUDIT='53f696d4907245e44b640a1a07bac2e6175edc70410e2bef9ddbcb65c4f35649'
BASIS='445ca154f3a334f5007e1475e6a8d179ef1c483b034233f8109aa7d58385e6d8'


def main(version=BASIS):
    if not re.fullmatch('[0-9a-f]{64}',version):
        raise ValueError('Expected run SHA-256')
    dest=ROOT/'review_basis'/version
    data=read_frozen(dest)
    scan=read_frozen(ROOT/'segment_axis_audit'/AUDIT)
    if scan['evidence']!=data['evidence'] or not data['segment_first']:
        raise ValueError('Inconsistent stages')
    missing={r[0]:r for r in scan['records']}
    audit=[['종목코드','기업','접수번호','기타축','단일부문문구','일반XML후보통과','1차선정','판정','범위재확인','2차분해사업부수']]
    parents=[['종목코드','기업','접수번호','연결범위','전사액원','1차선정','유형','사업부ID','명칭','금액원','원문셀','검산차이원','단일문구재확인']]
    children=[['종목코드','기업','접수번호','1차선정','사업부ID','사업부','사업부매출원','세부항목','매출원','원문셀','세부합계와사업부차이원','단일문구재확인']]
    for r in data['companies']:
        info=[r['c'],r['company'],r['receipt']]
        chosen=r['selected']
        details=r.get('verified_details',{})
        found=missing.get(r['c'])
        flag=bool(found and found[6] and chosen)
        if found:
            assert found[-1]==r['sha']
            audit.append(info+[found[5],found[6],found[8],chosen,r['reason'],flag,len(details)])
        if not chosen:
            assert not details and 'links' not in r
            continue
        ctx=r['ctx']
        assert ctx['axis']=='SegmentsAxis'
        total=sum(p['won'] for p in ctx['parents'])+sum(a['won'] for a in ctx['adjustments'])
        gap=total-ctx['total']
        assert abs(gap)*100<ctx['total']
        base=info+[ctx['scope'],ctx['total'],chosen]
        used={key for p in ctx['parents'] for key in p['refs']}|{a['ref'] for a in ctx['adjustments']}
        for p in ctx['parents']:
            parents.append(base+['사업부',p['id'],p['name'],p['won'],'+'.join(p['refs']),gap,flag])
            parts=details.get(str(p['id']),[])
            delta=sum(f['won'] for f in parts)-p['won']
            for f in parts:
                assert f['ref'] not in used and abs(delta)*20<p['won']
                used.add(f['ref'])
                children.append(info+[chosen,p['id'],p['name'],p['won'],f['label'],f['won'],f['ref'],delta,flag])
        for a in ctx['adjustments']:
            parents.append(base+['조정','',a['name'],a['won'],a['ref'],gap,flag])
    hashes={}
    for file,rows in [('missing433.csv',audit),('stage1.csv',parents),('stage2.csv',children)]:
        path=dest/file
        with path.open('w',encoding='utf-8-sig',newline='') as fp:
            csv.writer(fp).writerows([["'"+v if isinstance(v,str) and v.startswith(('=','+','@')) else v for v in row] for row in rows])
        hashes[file]=sha256(path.read_bytes()).hexdigest()
        print(file,len(rows)-1,len({r[0] for r in rows[1:]}))
    (dest/'exports.json').write_text(json.dumps(hashes,indent=2))
    print(Counter(r[6] for r in parents[1:]))


if __name__=='__main__':
    main(sys.argv[1] if len(sys.argv)>1 else BASIS)

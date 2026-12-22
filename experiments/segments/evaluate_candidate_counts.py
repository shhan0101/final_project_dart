"""Evaluation only. Compare previously frozen candidate evidence, never select a table."""
from evaluate_all_tables import ROOT,RUN,DEST,write,sha256,json,csv,defaultdict,Counter
import re
key='29bfce4af2d2c2cc69080271ad35e368aedba848a7b9029aaf853fabb639daed'
raw=(ROOT/'all_table_candidates'/RUN/('clues-'+key+'.json')).read_bytes()
assert sha256(raw).hexdigest()==key
cl=json.loads(raw)['records']
def rows(f):
    with (DEST/f).open(encoding='utf-8-sig') as fp:
        return list(csv.DictReader(fp))
cs=rows('companies.csv')
allrows=rows('candidates.csv')
sel=rows('priority.csv')
def amounts(r):
    return [x.split(' ',1) for x in r['구성원문셀과금액원'].split(' | ')]
def signature(r):
    return tuple(sorted((''.join(x.rsplit(' ',1)[0].split()),int(x.rsplit(' ',1)[1])) for _,x in amounts(r)))

def strong(r,examples):
    if not int(r['본문표수']):
        return '본문 미검증'
    c=r['종목코드']
    def valid(k,i,s):
        con=bool(re.search('연결(?:회사|대상|실체|기업|그룹|재무제표|기준|법인|집단)',s))
        if r['공시범위']=='연결':
            if not con or re.search('별도|개별|당사는|지배기업은|지배회사는|종속기업은|종속회사는',s):
                return False
        elif r['공시범위']!='별도' or con or not re.search('당사|회사|별도|개별',s):
            return False
        if not re.search('영업부문|보고부문|보고대상부문|사업부문|제1108호',s):
            return False
        if re.search('전기에는|과거에는|단일.{0,10}아니|하나로통합하여|각각하나의|부문중하나|하나의부문으로통합하',s):
            return False
        examples.setdefault(k,(i,s))
        return True
    return ['명확한 문구 미확인','단일 단서','복수 단서','양쪽 단서'][sum(n*any(valid(k,i,s) for i,s in cl[c][k]) for n,k in [(1,'single'),(2,'multi')])]

def group_tables(rows):
    tables=defaultdict(lambda:defaultdict(set))
    for r in rows:
        tables[r['종목코드']][r['표']].add(signature(r))
    grouped=defaultdict(lambda:defaultdict(list))
    for c,t in tables.items():
        for ref,signatures in t.items():
            grouped[c][frozenset(signatures)].append(ref)
    return grouped

wide=group_tables([r for r in allrows if r['검산']!='미검산'])
focus=group_tables(sel)
company_rows=[]
table_rows=[]
for r in cs:
    c=r['종목코드']
    info={k:r[k] for k in ('시장','종목코드','회사','접수번호','공시범위')}
    examples={}
    tag=strong(r,examples)
    d=dict(info,검산표수=sum(map(len,wide[c].values())),검산중복제거=len(wide[c]),
           우선표수=int(r['우선표수']),우선중복제거=len(focus[c]),문구검토=tag)
    for k,field in [('single','단일'),('multi','복수')]:
        d[field+'행'],d[field+'근거']=examples.get(k,('',''))
    company_rows.append(d)
    for j,(sigs,ids) in enumerate(focus[c].items(),1):
        table_rows.append(dict(info,후보순번=j,원문표=' / '.join(ids),동일구성표수=len(ids),
                          문구검토=tag,구성해석수=len(sigs),항목과원화금액=json.dumps(sorted(sigs),ensure_ascii=False)))
write('dedup_companies.csv',company_rows)
write('dedup_tables.csv',table_rows)
print(len(table_rows),Counter((r['우선표수']>0,r['문구검토']) for r in company_rows))

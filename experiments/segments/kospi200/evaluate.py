"""Validate provisional labels, optionally score a model on exactly 20 companies."""
import argparse
import json
from collections import Counter, defaultdict
import csv
import sqlite3
from contextlib import closing
from extract import HERE, DEST, sample
from audit30 import xml
from collect import business, match_company, openai_themes, store_matches
from prototype import build


def score(reference, predictions):
    hits = len(reference & predictions)
    def ratio(x,y):
        return round(x/y,4) if y else None
    return dict(tp=hits, fp=len(predictions-reference), fn=len(reference-predictions),
                precision=ratio(hits,len(predictions)), recall=ratio(hits,len(reference)),
                f1=ratio(2*hits,len(reference)+len(predictions)))


def export(db, folder):
    for table in ('filings','segment_revenues','review_queue','theme_revenue'):
        cur=db.execute('SELECT * FROM '+table)
        with (folder/(table+'.csv')).open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.writer(stream)
            w.writerow([d[0] for d in cur.description])
            w.writerows(cur)


def evaluate(db, agent=None):
    q=db.execute
    themes=[x[0] for x in q('SELECT name FROM themes')]
    groups=defaultdict(dict)
    with (HERE/'review.tsv').open(encoding='utf8') as f:
        for row in csv.DictReader(f,delimiter='\t'):
            arr=groups[row['company']].setdefault(row['segment'],[])
            if row['theme']:
                arr.append({k:row[k] for k in ('theme','relation','reason','evidence')})
    if len(groups)!=20 or len(themes)!=22:
        raise ValueError('Expected 20 firms and 22 themes')
    reference,predictions=set(),set()
    cells=set()
    counts=Counter()
    evidence_chars=[]
    q("DELETE FROM theme_matches")
    q("DELETE FROM review_queue WHERE stage='theme'")
    for company, labels in groups.items():
        f=dict(q('SELECT * FROM filings WHERE company=?',(company,)).fetchone())
        n=f['receipt']
        if n in {r['receipt'] for r in sample}:
            raise ValueError('Prior sample overlap')
        segs=[dict(row) for row in q("SELECT cell_id,segment,basis FROM segment_revenues WHERE receipt=? AND amount_krw IS NOT NULL AND status IN ('XBRL_MATCH','SINGLE_SEGMENT','XML_ONLY')",(n,))]
        if set(labels)!={s['segment'] for s in segs} or len(segs)!=len(labels):
            raise ValueError(company+' segment mismatch')
        counts['single' if len(segs)==1 else 'multi']+=1
        payload=dict(company=company,receipt=n,scope=f['scope'],metric=f['metric'],period=f['period'],
                     segments=segs,themes=themes,business=business(xml(f)))
        evidence_chars.append(len(payload['business']))
        reviewed=match_company(lambda _:dict(segments=[dict(cell_id=s['cell_id'],matches=labels[s['segment']]) for s in segs]),payload)
        result=match_company(agent,payload) if agent else reviewed
        cells.update(result)
        for mapping,target in [(reviewed,reference),(result,predictions)]:
            target.update((key,m.theme,m.relation) for key,r in mapping.items() for m in r.matches)
        for key,r in result.items():
            if r.matches:
                store_matches(db,r,'agent2' if agent else 'codex-review.tsv',payload['business'])
            else:
                q("INSERT INTO review_queue VALUES (?,?,?,?)",(n,'theme',key,'관련 근거 미확정'))
    if len(cells)!=43 or counts!=Counter(single=10,multi=10):
        raise ValueError('Unexpected pilot composition')
    stats=dict(mode='live' if agent else 'codex_review',firms=len(groups),segments=len(cells),
               matched=len({x[0] for x in predictions}),links=len(predictions),
               relations=dict(Counter(x[2] for x in predictions)),distinct_themes=len({x[1] for x in predictions}),
               business_chars=sum(evidence_chars),source_validated_links=len(predictions))
    if agent:
        stats['theme']=score({x[:2] for x in reference},{x[:2] for x in predictions})
        stats['theme_relation']=score(reference,predictions)
        stats['exact_segments']=sum({p for p in predictions if p[0]==c}=={r for r in reference if r[0]==c} for c in cells)
        stats['differences']=dict(missing=sorted(reference-predictions),extra=sorted(predictions-reference))
    return stats


def main(live):
    folder=DEST/('live20' if live else 'review20')
    folder.mkdir(exist_ok=True)
    path=folder/'segments.sqlite'
    with closing(sqlite3.connect((DEST/'segments.sqlite').as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(path)) as db:
        db.row_factory=sqlite3.Row
        src.backup(db)
        db.execute('PRAGMA foreign_keys=ON')
        with (HERE/'review.tsv').open(encoding='utf8') as f:
            companies=sorted({r['company'] for r in csv.DictReader(f,delimiter='\t')})
        if len(companies)!=20:
            raise ValueError('Pilot size mismatch')
        with db:
            db.execute("DELETE FROM filings WHERE company NOT IN ("+','.join('?'*20)+")",companies)
            stats=evaluate(db,openai_themes() if live else None)
        export(db,folder)
        print(stats)
        (folder/'metrics.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    build(path,live)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--live',action='store_true',help='Paid theme requests, 20 firms only')
    main(p.parse_args().live)

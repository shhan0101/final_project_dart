"""Run from the repository root. Offline only."""
import sys, csv, sqlite3
from pathlib import Path
from contextlib import closing
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from audit30 import reports, read_xbrl, out, sample
from collect import collect_batch, read_json, PILOT_EXCLUSIONS

DEST = out / 'kospi200'

def main():
    with (HERE/'members.csv').open(encoding='utf8') as f:
        members = list(csv.DictReader(f))
    codes = {r['code'] for r in members}
    cohort = [r for r in reports if r['code'] in codes]
    if len(members)!=200 or len(codes)!=200 or {r['code'] for r in cohort}!=codes or len(cohort)!=200:
        raise ValueError('Expected 200 unique reports')
    if set(PILOT_EXCLUSIONS).intersection(r['receipt'] for r in cohort):
        raise ValueError('Excluded filing in cohort')
    print('Prior sample overlap',len(codes.intersection(r['code'] for r in sample)))
    DEST.mkdir(parents=True,exist_ok=True)
    dates, facts = read_xbrl(cohort)
    with closing(sqlite3.connect(DEST/'segments.sqlite')) as db:
        collect_batch(db,DEST,read_json('themes.json'),dates,facts,{},None,{},'none',True,None,frozenset(),cohort)
        if db.execute('SELECT count(*) FROM filings').fetchone()[0]!=200:
            raise ValueError('Unexpected database population')

if __name__=='__main__':
    main()

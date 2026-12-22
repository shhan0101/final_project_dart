"""Build a standalone evidence viewer from one verified 2026Q3 SQLite snapshot."""
from pipeline_paths import LEGACY_INPUT
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from audit30 import BASE, out, rows


def source_tables(filing: dict) -> dict:
    n = filing['receipt']
    if not re.fullmatch(r'\d{14}', n):
        raise ValueError('Invalid receipt')
    targets = {}
    for row in filing['segments']:
        _, tid, address = row['cell_id'].split(':')
        targets.setdefault(tid, {})[address] = row['raw']
    if not targets:
        return {}
    data = (LEGACY_INPUT / n / (n + '.xml')).read_bytes()
    if hashlib.sha256(data).hexdigest() != filing['sha256']:
        raise ValueError(f'{n} XML changed since verification')
    s = data.decode('utf-8-sig')
    starts = [m.start() for m in re.finditer('<TABLE ', s)]
    result = {}
    for tid, expected in targets.items():
        start = starts[int(tid[1:])-1]
        cells = rows(s[start:s.index('</TABLE>',start)])
        grid = {}
        found = {}
        for (y,x),(text,attrs) in cells.items():
            address = f'R{y}C{x}'
            grid.setdefault(y,[]).append([address,text,int(attrs.get('ROWSPAN',1)),int(attrs.get('COLSPAN',1))])
            if address in expected:
                found[address] = text
        if found != expected:
            raise ValueError(f'{n} {tid} source cell mismatch')
        result[tid] = list(grid.values())
    return result


def snapshot(path: Path) -> dict:
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Invalid database')
        def query(sql: str,*params: str) -> list[dict]:
            return [dict(x) for x in db.execute(sql,params)]
        companies = query('SELECT * FROM filings ORDER BY rowid')
        for f in companies:
            f['segments'] = query('SELECT * FROM segment_revenues WHERE receipt=? ORDER BY rowid', f['receipt'])
            f['review'] = query('SELECT * FROM review_queue WHERE receipt=?', f['receipt'])
            for row in f['segments']:
                row['matches'] = query('SELECT * FROM theme_matches WHERE cell_id=? ORDER BY theme',row['cell_id'])
            f['tables'] = source_tables(f)
        return {'companies':companies,'themes':[r[0] for r in db.execute('SELECT name FROM themes ORDER BY rowid')]}


def build(path: Path, live: bool=False) -> Path:
    data = snapshot(path)
    data['live'] = live
    payload = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    template = (BASE/'viewer.html').read_text(encoding='utf8')
    target = path.parent/'index.html'
    target.write_text(template.replace('/*SNAPSHOT*/null',payload),encoding='utf8')
    print(target)
    return target


if __name__ == '__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--live',action='store_true',help='Run both agents with external API calls')
    cli.add_argument('--view-only',action='store_true',help='Rebuild from the existing database')
    args=cli.parse_args()
    path=out/'pilot28'/('live' if args.live else 'fresh')/'segments.sqlite'
    if not args.view_only:
        from collect import PILOT_EXCLUSIONS,openai_picker,openai_themes,run
        run(path,BASE/'theme_decisions.json',openai_picker() if args.live else None,
            fresh=True,theme_agent=openai_themes() if args.live else None,excluded=frozenset(PILOT_EXCLUSIONS))
    build(path,args.live)


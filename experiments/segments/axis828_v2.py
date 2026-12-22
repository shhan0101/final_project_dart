"""Offline 2026-Q3 KOSPI rerun. Run here with python axis828_v2.py."""
from pipeline_paths import DART_ARCHIVE
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
import re
import sys

BASE = Path('results/q3_828_axis_audit/v2').resolve()
BASE.mkdir(parents=True, exist_ok=True)
MEMBERS = Path('results/kospi_members.csv').resolve()
INDEX = DART_ARCHIVE / 'xml_index.csv'


def isolate(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo'):
        raise PermissionError('offline')
    if event != 'open' or not isinstance(args[0], str):
        return
    path = Path(os.path.abspath(args[0]))
    if path in (MEMBERS, INDEX) or path.is_relative_to(BASE):
        return
    if path.is_relative_to(BASE.parent.parent) or path.suffix.lower() in {
        '.csv', '.xlsx', '.xls', '.sqlite', '.db', '.jsonl', '.tsv', '.env'
    }:
        raise PermissionError(path)


sys.addaudithook(isolate)
from axis828_extract import extract, universe, ROOT
from axis828_report import SEG, SC, digest, tags
from table_search50 import Table
from extract_selected import Grid


def get_evidence(job):
    d = extract(job)
    relevant = [f for f in tags(d) if SEG in f['dims'] or set(f['dims']) == {SC}]
    ids = {f['table'] for f in relevant}
    if not ids:
        return d
    path = ROOT/'main'/d['code']/(d['receipt']+'.xml')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != d['sha']:
        raise ValueError('XML changed during run')
    text = raw.decode('utf-8-sig')
    headings = {}
    for i, m in enumerate(re.finditer(r'<TABLE .*?</TABLE>', text, re.S), 1):
        tid = f'T{i}'
        if tid not in ids:
            continue
        t = Table(i, m[0], '', '', '')
        grid = Grid(t)
        for f in relevant:
            if f['table'] != tid:
                continue
            key = f['cell']
            y, x = map(int, re.findall(r'\d+', key))
            above = grid.path(grid.at(z, x) for z in range(1, y))
            left = grid.left(y, x)
            headings[tid+':'+key] = {
                'paths': [[(k, t.cells[k][:120]) for k in keys][-14:] for keys in (above, left)],
                'neg': t.meta[key].get('ANEGATED', ''),
                'raw': t.cells[key]
            }
    d['headings'] = headings
    return d


def collect():
    jobs = universe()
    if len(jobs) != 828 or len({c for c, _, _ in jobs}) != 828:
        raise ValueError('Unexpected cohort')
    paths = [INDEX, MEMBERS, Path(__file__)] + [Path(n+'.py') for n in (
        'axis828_extract', 'axis828_report', 'table_search50', 'extract_selected',
        'verify_selected', 'period_gate', 'q3_detail', 'revenue_rescue')]
    inputs = {p.name: digest(p) for p in paths}
    tmp = BASE/'evidence.tmp'
    with ProcessPoolExecutor(8) as pool, tmp.open('w', encoding='utf8') as stream:
        for i, d in enumerate(pool.map(get_evidence, jobs), 1):
            if d['warnings']:
                raise ValueError((d['code'], d['warnings']))
            stream.write(json.dumps(d, ensure_ascii=False)+'\n')
            if i % 100 == 0:
                print(i, flush=True)
    if inputs != {p.name: digest(p) for p in paths}:
        raise ValueError('Inputs changed during run')
    key = digest(tmp)
    folder = BASE/key
    folder.mkdir(exist_ok=True)
    tmp.replace(folder/'evidence.jsonl')
    (folder/'inputs.json').write_text(json.dumps(inputs, indent=2), encoding='utf8')
    print(key, flush=True)
    return folder


if __name__ == '__main__':
    folder = collect()
    if '--collect-only' not in sys.argv:
        from axis828_reconcile import publish
        publish(folder)

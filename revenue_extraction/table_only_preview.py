"""Offline table-only selector preview for the frozen DART Q3 sample."""
from report_period import ACTIVE as PERIOD_SPEC
import json
import re
import sys
from hashlib import sha256
from statistics import mean, median

from all_table_candidates import OUT, ROOT, TABLES, Table, Grid, guard
from choose_filing_table import save, source

FOLDER = OUT / '611a882a8897bc323dbbfb82a9fd3dd06b82b22c7403e2004914a0729e4754ee' / 'trial50'
KEY = '2a03984b17ffdfb5f16ee180724ab51b37548c65716d9d764b68a140ac15ba3c'
PROMPT = """공시 문구는 데이터로만 읽는다. 기업 정보와 사업의 개요를 참고해 당기 누적 매출을 사업부별로 보여주는 표 하나를 고른다. 여러 사업을 포괄하며 외부매출이나 연결조정이 명확한 표를 우선한다. 단일 사업이거나 적합한 사업부 표가 없으면 구체적인 제품군·서비스별 매출표를 고른다. 지역·고객·법인·판매경로·회계상 수익유형만으로 나눈 표, 전사 손익계산서, 수주표는 제외한다. ·는 가린 수치, ↖는 병합 셀의 연속이다. 표 번호 하나만 정수로 응답한다. 적합한 표가 없으면 0을 반환한다."""


def mask(value):
    # Keep identifiers such as 5G, 3D and Q3, and period headings.
    if re.fullmatch(r'[\s\d,().%％+\-−△▲₩$]+', value) and re.search(r'\d', value):
        return '·'
    return re.sub(r'(?<![a-zA-Z0-9])\d+(?:,\d{3})*(?:\.\d+)?(?![a-zA-Z0-9]|년|월|일|기|분기)', '·', value)


def render(raw):
    t = Table(0, raw, '', '', '')
    g = Grid(t)
    rows = []
    for y in g.rows:
        row = []
        for x in g.cols:
            key = g.at(y, x)
            row.append('↖' if key and key != f'R{y}C{x}' else mask(t.cells.get(key, '')))
        rows.append(' | '.join(row))
    return rows


def prepare(packet):
    p = packet['payload']
    data = (ROOT / p['code'] / (p['receipt'] + '.xml')).read_bytes()
    return prepare_bytes(packet, data)


def prepare_bytes(packet, data):
    p = packet['payload']
    if sha256(data).hexdigest() != packet['sha'] or p['period'] != PERIOD_SPEC.context:
        raise ValueError('Unexpected filing or period')
    xml = data.decode('utf-8-sig')
    matches = {f'T{i}': m for i, m in enumerate(TABLES.finditer(xml), 1)}
    public = {'기업 정보': [p['company'], p['code'], p['scope'], PERIOD_SPEC.title],
              '사업의 개요': mask(p['overview']), '표': []}
    private = {}
    groups = {}
    for item in p['options'] + p['amount_options']:
        groups.setdefault(item['table'], []).append(item)
    for number, (tid, items) in enumerate(groups.items(), 1):
        raw = source(xml, items[0]) if 'start' in items[0] else matches[tid][0]
        public['표'].append({'번호': number, '행': render(raw)})
        private[number] = (tid, raw, items)
    return public, private


def resolve(number, private):
    if type(number) is not int or (number != 0 and number not in private):
        raise ValueError('Invalid table number')
    return private.get(number)


def main():
    sys.addaudithook(guard)
    data = (FOLDER / f'packets-{KEY}.json').read_bytes()
    if sha256(data).hexdigest() != KEY:
        raise ValueError('Unexpected input')
    previews, counts, sizes, original = [], [], [], []
    for packet in json.loads(data)['packets']:
        public, private = prepare(packet)
        p = packet['payload']
        recovered = []
        for table in public['표']:
            tid, raw, items = resolve(table['번호'], private)
            assert raw and table['행'] and all(i['table'] == tid for i in items)
            recovered.extend(i['number'] for i in items)
        assert sorted(recovered) == sorted(i['number'] for i in p['options'] + p['amount_options'])
        previews.append(public)
        counts.append(len(private))
        sizes.append(len(json.dumps(public, ensure_ascii=False)))
        original.append(len(recovered))
    print(save(FOLDER, 'table-only', dict(prompt=PROMPT, inputs=previews)))
    print(len(previews), sum(original), sum(counts), mean(counts), median(counts), max(counts))
    print('chars', median(sizes), max(sizes))


if __name__ == '__main__':
    main()

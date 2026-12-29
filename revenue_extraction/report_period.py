"""One reporting period per process, selected before pipeline imports."""
import os
import re
from typing import NamedTuple

# December fiscal year ends. The CLI year is the reporting year, not the filing year.
SPECS = {
    'FY': ('12', '사업', 'FY', '연간'),
    'Q1': ('03', '분기', 'FQA', '1분기'),
    'H1': ('06', '반기', 'HYA', '반기'),
    'Q3': ('09', '분기', 'TQA', '3분기'),
}


class Period(NamedTuple):
    end: str
    kind: str
    context: str
    label: str
    title: str
    header: str

    @property
    def past(self):
        return rf'(?!{self.end[:4]})[12][0-9]{{3}}'


def make(year, period):
    if not re.fullmatch(r'[12][0-9]{3}', str(year)) or period not in SPECS:
        raise ValueError('Expected YYYY and FY, Q1, H1 or Q3')
    month, kind, suffix, name = SPECS[period]
    end = f'{year}.{month}'
    span = f'{year}년 1~{int(month)}월 누적'
    title = f'{year}년 {int(month)}월 누적'
    header = f'{year}년{name}|{year}년{int(month)}월'
    if period == 'FY':
        span = title = f'{year}년 연간'
        header = f'{year}년|{year}[.]12'
    return Period(end, kind, f'CFY{year}d{suffix}', span, title, header)


def from_context(context):
    for key, (_, _, suffix, _) in SPECS.items():
        if isinstance(context, str) and re.fullmatch('CFY[12][0-9]{3}d' + suffix, context):
            return make(context[3:7], key)
    raise ValueError('Unsupported DART period')


PERIODS = {key.lower(): make(2025 if key == 'FY' else 2026, key) for key in SPECS}
ACTIVE = from_context(os.environ.get('DART_SCAN_CONTEXT', PERIODS['q3'].context))


def scan_env():
    # Scanner child and its Windows process pool import period-bound modules afresh.
    return dict(os.environ, DART_SCAN_CONTEXT=ACTIVE.context)


def pinned_period(run):
    """Read the same digest-pinned metadata before importing period-bound modules."""
    import json
    from hashlib import sha256
    from pipeline_paths import PIPELINE33
    if not re.fullmatch('[a-zA-Z0-9_-]+', run):
        raise ValueError('Invalid run ID')
    path, = (PIPELINE33 / run).glob('cohort-*.json')
    raw = path.read_bytes()
    if path.stem != 'cohort-' + sha256(raw).hexdigest():
        raise ValueError('Changed cohort')
    return from_context(json.loads(raw)['period'])


def filings(spec, codes):
    """Select exactly one main DART filing per code, never borrow a different period."""
    import csv
    from pipeline_paths import DART_ARCHIVE
    selected = {}
    with (DART_ARCHIVE / 'xml_index.csv').open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            code = row['종목코드']
            if code not in codes or (row['구분'], row['결산기'], row['종류']) != ('본문', spec.end, spec.kind):
                continue
            receipt = row['접수번호']
            if (code in selected or not re.fullmatch('[0-9A-Z]{6}', code)
                    or not re.fullmatch('[0-9]{14}', receipt)
                    or row['경로'].replace(chr(92), '/') != f'main/{code}/{receipt}.xml'):
                raise ValueError(f'{code} {spec.end} 공시 중복 또는 경로 오류')
            selected[code] = dict(receipt=receipt, index_sha=row['SHA256'])
    return selected

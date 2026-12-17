from run_table_only50 import *
H='b55aea687e069d8e910b29b12cc356f588cc14d020a4de0d9f4b330120661918'
import io
import re
import html
from decimal import Decimal
from pathlib import Path
import openpyxl
from lxml import etree

OUT = trial.HERE / 'results' / 'evaluation_only' / ('table-only-' + H[:12])


def reference(r):
    code = r['code']
    folder = 'epic_excel' if r['market']=='KOSPI' else 'epic_excel_kosdaq'
    raw = (trial.HERE/'results'/folder/(code+'.xlsx')).read_bytes()
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    assert str(wb['Cover']['D9'].value).removeprefix('A') == code
    q = list(wb['FS-Q'].iter_rows(max_row=65,max_col=58,values_only=True))
    wb.close()
    assert '백만원' in q[6][1] and [str(x)[:7] for x in q[6][55:58]] == ['2026-03','2026-06','2026-09']
    def cumulative(row):
        parts = row[55:58]
        if all(type(x) in (int,float) for x in parts):
            return round(sum(Decimal(str(x))*1000000 for x in parts))
    assert q[8][1] in ('매출액','영업수익')
    stop = next(i for i,row in enumerate(q) if row[1]=='매출총이익')
    rows = [[i+1,q[i][1],cumulative(q[i])] for i in range(10,stop) if q[i][1]]
    return dict(sha=sha256(raw).hexdigest(), total=cumulative(q[8]), rows=rows)


def table(raw):
    raw = re.sub(r'&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+)\;)', '&amp;', raw)
    root = etree.fromstring(raw.encode(), etree.XMLParser(resolve_entities=False, no_network=True))
    rows = []
    for tr in root.iter('TR'):
        if next(tr.iterancestors('TABLE')) is not root:
            continue
        row = []
        for c in tr:
            if c.tag not in ('TH','TD','TE'):
                continue
            tag = 'th' if c.tag=='TH' or tr.getparent().tag=='THEAD' else 'td'
            spans = ' '.join(f'{k.lower()}="{int(c.get(k,"1"))}"' for k in ('ROWSPAN','COLSPAN'))
            text = html.escape(' '.join(t.strip() for t in c.itertext() if t.strip()))
            align = c.get('ALIGN','').lower()
            align = align if align in ('left','right','center') else 'left'
            row.append(f'<{tag} {spans} style="text-align:{align}">{text}</{tag}>')
        rows.append('<tr>'+''.join(row)+'</tr>')
    assert rows
    return '<table>'+''.join(rows)+'</table>'


def price(u):
    d = u['input_tokens_details']
    w = d['cache_write_tokens_details']
    assert w['ttl_30m_tokens'] + w['ttl_12h_tokens'] == d['cache_write_tokens']
    normal = u['input_tokens'] - d['cached_tokens'] - d['cache_write_tokens']
    return (normal*.1 + w['ttl_30m_tokens']*.125 + w['ttl_12h_tokens']*.25
            + d['cached_tokens']*.01 + u['output_tokens']*.5)/1e6


def main(gate_hash=None):
    rs=pinned(DEST/f'frozen-{H}.json',H)['results']
    out = OUT
    if gate_hash:
        if not re.fullmatch('[a-f0-9]{64}',gate_hash):
            raise ValueError('Invalid gate hash')
        gate = pinned(DEST/('gate-'+H[:16])/f'handoff-{gate_hash}.json',gate_hash)
        assert gate['source']==H
        out = OUT.parent/('segment-gate-'+gate_hash[:12])
        for r,g in zip(rs,gate['results'],strict=True):
            assert (r['code'],r['table'],r['number'],r['filing_sha']) == (g['code'],g['original_table'],g['original_number'],g['filing_sha'])
            assert g['number'] and (g['status']=='reselected') == (r['number']!=g['number'])
            assert g['calls'][0]['allowed']==[0,r['number']]
            if len(g['calls'])>1:
                assert r['number'] not in g['calls'][1]['allowed']
            r.update(g)
            r['gatePrice']=sum(price(c['usage']) for c in g['calls'])
    packets = pinned(FOLDER/f'packets-{KEY}.json',KEY)['packets']
    assert len(packets)==len(rs)==50
    for r, packet in zip(rs,packets):
        public,private = prepare(packet)
        p = packet['payload']
        assert r['code']==p['code'] and r['filing_sha']==packet['sha']
        if r['number']:
            tid, raw, _ = resolve(r['number'],private)
            assert tid == r['table'] and raw == r['raw']
        r['tables'] = []
        for i,(tid,raw,items) in private.items():
            unit = list(dict.fromkeys(str(o['unit']) for o in items if o.get('unit')))
            try:
                view = table(raw)
            except etree.XMLSyntaxError:
                if i == r['number']:
                    raise
                view = '<p>중첩 표로 원문 조각 표시</p><pre>'+html.escape(raw)+'</pre>'
            r['tables'].append(dict(tid=tid, html=view, unit=unit or items[0].get('units',[]), masked=public['표'][i-1]['행']))
        r['overview'] = public['사업의 개요']
        r['price'] = price(r['usage'])
        if gate_hash:
            r['price'] += r['gatePrice']
            r['usage'] = {k:r['usage'][k]+sum(c['usage'][k] for c in r['calls'])
                          for k in ('input_tokens','output_tokens')}
        if 'first' in r:
            r['price'] += price(r['first']['usage'])
        r['ref'] = reference(r)
    print(sum(r['price'] for r in rs),sum(bool(r['ref']['rows']) for r in rs))
    out.mkdir(parents=True, exist_ok=True)
    tpl = Path(__file__).with_name('table_only50.html').read_text(encoding='utf8')
    data = json.dumps(rs,ensure_ascii=False).replace('<',r'\u003c')
    (out/'index.html').write_text(tpl.replace('__ROWS__', data),encoding='utf8')
    print(out)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--gate')
    main(parser.parse_args().gate)

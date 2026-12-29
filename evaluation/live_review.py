"""Read hash-pinned results only. Cost is the project's flat-rate estimate."""
import hashlib
import json


def load_live(dest):
    hashes = []
    def read(path):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if path.stem.split('-')[-1] != digest:
            raise ValueError(path)
        hashes.append(digest)
        return json.loads(raw)

    def one(folder, tag):
        path, = folder.glob(tag+'-*.json')
        return read(path)

    cfg = one(dest,'cohort')
    pre, = dest.parent.glob('*/'+cfg['source_preflight'])
    rows = read(pre)['rows']
    config, = dest.glob('config-*.json')
    stage = one(config.with_suffix(''),'frozen')
    if stage['settings'] != config.name or read(config)['cohort'] != cfg:
        raise ValueError('settings mismatch')
    themes = dest/'theme30'
    manifest = one(themes,'frozen')
    settings = read(themes/manifest['settings'])
    if settings['source'] != next(config.with_suffix('').glob('frozen-*.json')).name:
        raise ValueError('theme source mismatch')
    mapped = {r['code']:r for r in (read(themes/f) for f in manifest['files'])}
    extra = {}
    tags = {}
    base = len(hashes)
    if (dest/'final_themes').exists():
        frozen = one(dest/'final_themes','frozen')
        if frozen['source'] != settings['source'] or frozen['batches']['theme30']!=next(themes.glob('frozen-*.json')).name:
            raise ValueError('final themes mismatch')
        tags = frozen['mappings']
        sub = dest/'product_themes'
        for name in read(sub/frozen['batches']['product_themes'])['files']:
            record = read(sub/name)
            extra[record['code']] = record
    end = len(hashes)
    used=set()
    def badge(sid, label, amount):
        t=tags.get(sid)
        if not t:
            return {}
        if t['segment_name']!=label or t['segment_revenue']!=amount or sid in used:
            raise ValueError('theme identity '+sid)
        used.add(sid)
        return {k:t.get(k) for k in ('theme','reason','evidence','subs')}
    totals = {}
    ids = set()
    for row,x in zip(rows,stage['results'],strict=True):
        code = row['code']
        if code != x['code'] or row['receipt'] != x['receipt'] or int(row['total']) != x['total']:
            raise ValueError(code)
        parts = []
        gap = None
        reason = ''
        maps = mapped.get(code,{})
        if maps and (maps['receipt'] != x['receipt'] or maps['filing_sha'] != x['filing_sha']):
            raise ValueError('theme filing mismatch')
        if not extra:
            tags.update({v['segment_id']:v for v in maps.get('mappings',[])})
        if x.get('product_checked'):
            gap = x['product_gap']
            for i,(label,amount,cell,*_) in enumerate(x['projection'][0]):
                parts.append(dict(name=label,amount=str(amount),table=x['final_table']+':'+cell,
                                  **badge(f'{code}-p{i}',label,amount)))
        elif x['level']=='SEGMENT' and x['checked']:
            gap = x['gap']
            final = one(dest/'composition'/code,'frozen')
            groups = iter(enumerate(final['composition']['groups']))
            for i,p in enumerate(x['parents']):
                tag = badge(f'{code}-{i}',p['name'],p['krw'])
                gi,group = next(groups) if not p['adjustment'] and p['krw']>0 else (None,{})
                if group and group['name']!=p['name']:
                    raise ValueError('composition order '+code)
                detail = next((v for v in x['details'] if v['parent']['value']==p['value']),{})
                children = [dict(name=v['label'],table=v['ref'],
                                 amount=str(v['amount']) if v['amount'] is not None else None,
                                 **badge(f'{code}-g{gi}p{j}',p['name']+' / '+v['label'],v['amount']))
                            for j,v in enumerate(group.get('parts',[]))]
                for child, part in zip(children,group.get('parts',[]),strict=True):
                    if part['kind']=='unallocated' and part['label']=='미분류 잔여':
                        base=group['denominator']
                        remainder=base-sum(v['amount'] for v in group['parts'] if v['amount'] is not None)
                        if (base<=0 or remainder<0 or abs(remainder/base-part['within'])>1e-10
                                or part.get('computed_amount',remainder)!=remainder):
                            raise ValueError('residual mismatch '+code)
                        child.update(computed=str(remainder),within=f"{part['within']:.2%}")
                parts.append(dict(name=p['name'],amount=str(p['krw']),table=p['table']+':'+p['value'],
                                  adjustment=p['adjustment'],children=children,status=detail.get('status'),
                                  **tag))
        else:
            recovery = one(dest/'recovery3'/code,'result')
            reason = ' · '.join([recovery['why']]+[err[-1] for err in x['errors']])
        if gap is not None and sum(int(p['amount']) for p in parts)-x['total'] != gap:
            raise ValueError('sum mismatch '+code)
        calls = [('first',c) for c in x['first_calls']]
        calls += [('detail',read(dest/'calls'/c['file'])) for c in x['calls']]
        if maps.get('usage'):
            calls.append(('theme',maps))
        if extra.get(code,{}).get('usage'):
            calls.append(('theme',extra[code]))
        stats = dict(requests=0,tin=0,tout=0,cached=0,written=0,mcp=0,first=0,detail=0,theme=0)
        for kind,c in calls:
            if not c.get('id') or c['id'] in ids:
                raise ValueError('missing or duplicate response id')
            ids.add(c['id'])
            u = c['usage']
            stats['requests'] += 1
            stats[kind] += 1
            stats['tin'] += u['input_tokens']
            stats['tout'] += u['output_tokens']
            stats['cached'] += u['input_tokens_details']['cached_tokens']
            stats['written'] += u['input_tokens_details'].get('cache_write_tokens',0)
            stats['mcp'] += int(c.get('role')=='detail_after_mcp')
        for k,v in stats.items():
            totals[k] = totals.get(k,0)+v
        row.update(parts=parts,gap=gap,reason=reason,level=x['level'],forced=x['status']=='forced',
                   usage=stats,limit=None)
    if used!=set(tags):
        raise ValueError('unmatched themes')
    previous = hashlib.sha256(''.join(hashes[:base]+hashes[end:]).encode()).hexdigest()
    digest = hashlib.sha256(''.join(hashes).encode()).hexdigest()
    totals['flat_usd'] = (totals['tin'] + 5*totals['tout']) / 10000000
    return dict(rows=rows,digest=digest,previous=previous,usage=totals)

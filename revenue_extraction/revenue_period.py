"""Reject explicit conflicts with the requested calendar-year cumulative period."""
import re


def caption(pre):
    """Only a trailing title can qualify the next table. pre includes other tables."""
    tail = re.sub(r'[(\[]?\s*(?:금액)?단위\s*[:：][^)\]]{1,40}[)\]]?\s*$', '', pre[-180:]).strip()
    title = re.search(r'[<(\[〈【]([^<>()\[\]〈〉【】]{1,60})[>)\]〉】]$', tail)
    if title:
        return title[1]
    plain = re.search(r'(?:^|\s)([당전](?:분기|반기|기)(?:누적)?)$', tail)
    return plain[1] if plain else ''


def conflicts(text, spec):
    s = re.sub(r'\s+', '', text)
    end = int(spec.end[-2:])
    if re.search(r'전년|전분기|전반기|전전기|(?:^|[<(])전기(?:$|말|누적|매출|수익|[)>])', s):
        return True
    if any(y != spec.end[:4] for y in re.findall(r'(?<!\d)((?:19|20)\d\d)(?=년|연도|[./-]\d)', s)):
        return True
    if any(int(n) != end for n in re.findall(r'(?<!\d)(\d{1,2})개월', s)):
        return True
    if any(int(q)*3 != end for q in re.findall(r'(?<!\d)([1-4])분기', s)):
        return True
    if ('당분기' in s and end not in (3, 9)) or ('반기' in s and end != 6):
        return True
    if '연간' in s and end != 12:
        return True
    span = re.search(r'(?<!\d)(\d{1,2})월?[~∼～-](\d{1,2})월', s)
    if span and (int(span[1]), int(span[2])) != (1, end):
        return True
    dates = re.findall(r'(?<!\d)(?:19|20)\d\d[년./-](\d{1,2})[월./-](\d{1,2})', s)
    if len(dates) == 2:
        return tuple(map(int, dates[0])) != (1, 1) or int(dates[1][0]) != end
    month = re.fullmatch(r'(?:제\d+기)?(?:19|20)\d\d[년./-](\d{1,2})월?(?:누적)?', s)
    return bool(month and int(month[1]) != end)


def period_matches(t, grid, key, spec):
    ctx = t.meta[key].get('ACONTEXT', '')
    if ctx:
        return ctx == spec.context or ctx.startswith(spec.context + '_')
    y, x = map(int, re.findall(r'\d+', key))
    labels = grid.head(y, x) + grid.left(y, x)
    if any(conflicts(grid.val(k), spec) for k in labels):
        return False
    title = caption(t.pre)
    # Mixed captions introduce a comparison, so the cell's own headers decide.
    if re.search('당(?:분기|반기|기)', title) and re.search('전(?:분기|반기|기)', title):
        return True
    return not conflicts(title, spec)

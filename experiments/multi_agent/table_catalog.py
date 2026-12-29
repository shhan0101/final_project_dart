"""Read-only table tools for one verified DART filing. No model calls or classifications."""
from collections import Counter
from hashlib import sha256
import re

from all_table_candidates import TABLES
from choose_filing_table import sections
from table_search50 import Table, clean, flat


_PERIOD_CAPTION = re.compile(
    r'<\s*(?:(?:당|전전?)\s*(?:분기|반기|기)|제\s*\d+\s*기(?:\s*[1-4]?\s*분기|\s*반기)?)'
    r'(?:말|초|누적)?(?:\s*/\s*(?:당|전)(?:분기|반기|기))?\s*>'
)
_UNIT_CAPTION = re.compile(r'[(\[]?\s*단\s*위\s*[:：].{1,65}')


def unique(values):
    return list(dict.fromkeys(v for v in values if v))


def table_ranges(xml):
    """Keep legacy T numbers; isolate nested content and flag unsafe legacy coordinates."""
    ids = {m.start(): f"T{i}" for i, m in enumerate(TABLES.finditer(xml), 1)}
    spans, stack = [], []
    for tag in re.finditer(r"</?TABLE(?=[\s>])[^>]*>", xml):
        if tag[0].startswith("</"):
            if not stack:
                raise ValueError("unmatched table end")
            stack.pop()["end"] = tag.end()
            continue
        parent = stack[-1] if stack else None
        tid = ids.get(tag.start(), f"N{len(spans)+1}")
        span = dict(start=tag.start(), end=tag.end(), tid=tid, children=[],
                    parent=parent["tid"] if parent else None)
        if parent:
            parent["children"].append(span)
        spans.append(span)
        if not tag[0].endswith("/>"):
            stack.append(span)
    if stack:
        raise ValueError("unterminated table")
    return spans


class TableCatalog:
    def __init__(self, data: bytes, expected_sha: str):
        if sha256(data).hexdigest() != expected_sha:
            raise ValueError("filing hash mismatch")
        self.filing_sha = expected_sha
        xml = data.decode("utf-8-sig")
        marks, _ = sections(xml)
        matches = table_ranges(xml)
        self.tables, self.cards, self.index = {}, {}, {}
        j = -1
        previous = None
        for i, match in enumerate(matches):
            lo, hi = match["start"], match["end"]
            while j + 1 < len(marks) and marks[j + 1][0] < lo:
                j += 1
            start, stop, section = marks[j][1:] if j >= 0 else (0, marks[0][0] if marks else len(xml), "")
            left = max(start, previous.end_offset if previous else 0)
            right = min(stop, matches[i+1]["start"] if i+1 < len(matches) else len(xml))
            pre = clean(xml[left:lo])[-500:]
            post = clean(xml[hi:right])[:500]
            raw = xml[lo:hi]
            for child in reversed(match["children"]):
                raw = raw[:child["start"]-lo] + " " + raw[child["end"]-lo:]
            unit_table = None
            if (previous and not pre and previous.section == section
                    and not match["parent"] and len(previous.grid) == 1):
                caption = previous.text
                without_period = _PERIOD_CAPTION.sub('', caption).strip()
                if _UNIT_CAPTION.fullmatch(without_period):
                    unit_table = previous.id
                if without_period != caption and (unit_table or not without_period):
                    # Make the caption available to Finder, the cell reader and validator.
                    pre = caption
            t = Table(i+1, raw, section, pre, post)
            t.id = match["tid"]
            t.end_offset = hi
            self.tables[t.id] = t
            rows = len(t.grid)
            headers = unique(clean(h) for h in re.findall(r"<TH\b[^>]*>(.*?)</TH>", t.raw, re.S))
            labels = unique(v for k, v in t.cells.items() if re.fullmatch(r"R\d+C[12]", k)
                            and v not in headers and any(c.isalpha() for c in v) and len(v) <= 64)
            captions = unique(clean(c) for c in re.findall(r"<CAPTION\b[^>]*>(.*?)</CAPTION>", t.raw, re.S))
            units = re.findall(r"단\s*위\s*[:：]\s*([^)\]】\n]{1,50})", pre[-100:]+" "+t.text[:100])
            self.cards[t.id] = dict(table=t.id, section=section or None, title=captions or None,
                                    nested_in=match["parent"], has_children=bool(match["children"]),
                                    before=pre[-120:] or None, headers=headers[:12], label_samples=labels[:10],
                                    first_row=t.grid[0][:180] if rows else None,
                                    rows=rows, contexts=t.ctx[:8], unit_hints=unique(units),
                                    preceding_unit_table=unit_table)
            self.index[t.id] = flat(" ".join((section, pre, t.text, post))).casefold()
            if not match["parent"]:
                previous = t

    def list_sections(self):
        return list(Counter(c["section"] for c in self.cards.values()).items())

    def search_tables(self, query="", section=None, cursor=0, limit=8):
        """Empty query lists tables in filing order. All hits remain pageable."""
        if cursor < 0 or not 1 <= limit <= 20:
            raise ValueError("invalid page")
        terms = [flat(q).casefold() for q in query.split()]
        hits = []
        for tid, text in self.index.items():
            card = self.cards[tid]
            if section is not None and section != card["section"]:
                continue
            score = sum(term in text for term in terms)
            if score:
                body = flat(self.tables[tid].text).casefold()
                score += sum(term in body for term in terms)
            if score or not terms:
                hits.append((score, card))
        hits.sort(key=lambda hit: -hit[0])
        end = cursor + limit
        return dict(total=len(hits), tables=[card for _, card in hits[cursor:end]],
                    next_cursor=end if end < len(hits) else None)

    def read_table(self, table_id, start=1, count=12):
        t = self.tables[table_id]
        if not 1 <= start <= max(1, len(t.grid)) or not 1 <= count <= 30:
            raise ValueError("invalid rows")
        end = min(start + count - 1, len(t.grid))
        return dict(table=table_id, rows=t.grid[start-1:end],
                    next_row=end+1 if end < len(t.grid) else None)

    def read_context(self, table_id):
        t = self.tables[table_id]
        unit_id = self.cards[table_id]["preceding_unit_table"]
        return dict(section=t.section, before=t.pre, after=t.post, unit_source=unit_id,
                    unit_text=self.tables[unit_id].text if unit_id else None)

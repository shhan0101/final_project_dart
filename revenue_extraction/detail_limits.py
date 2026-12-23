"""Shared integer checks for disclosed detail and ETF weights."""


def rounding_limit(parent_scale, child_scales):
    """Half a last displayed digit per independent cell, rounded down once."""
    return (parent_scale + sum(child_scales)) // 2


def total_scale(row):
    """Old records without statement precision get one base currency unit."""
    return row.get('precision') or (row.get('total_source') or {}).get('scale') or 1


def source_scale(part):
    """A grouped amount carries the precision of every contributing cell."""
    if part.get('sources'):
        return sum(cell['scale'] for cell in part['sources'])
    from table_search50 import SCALES
    return SCALES[part['unit']]


def parts_limit(precision, parts):
    return rounding_limit(precision, (source_scale(p) for p in parts))


def too_much_missing(missing, parent):
    return missing * 100 >= parent * 30

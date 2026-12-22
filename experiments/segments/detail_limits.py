"""Shared integer checks for disclosed detail and ETF weights."""


def rounding_limit(parent_scale, child_scales):
    return (parent_scale + sum(child_scales)) // 2


def too_much_missing(missing, parent):
    return missing * 100 >= parent * 30

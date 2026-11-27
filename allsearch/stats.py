"""Uncertainty for recall measured on a handful of known studies (standard library only).

The interval treats known studies as independent draws. They rarely are, and
studies used to build a search say nothing about it, so read it as optimistic.
"""
import hashlib
import math


def _tail(n, p, first, last):
    """P(first <= X <= last) for X ~ Binomial(n, p), 0 < p < 1."""
    log_p, log_q = math.log(p), math.log1p(-p)
    return math.fsum(math.exp(
        math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
        + k * log_p + (n - k) * log_q) for k in range(first, last + 1))


def _solve(function, target, increasing):
    low, high = 1e-12, 1 - 1e-12
    for _ in range(100):
        middle = (low + high) / 2
        if (function(middle) < target) == increasing:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def exact_interval(found, total, level=0.95):
    """Two-sided Clopper-Pearson interval, or None when there is nothing to measure."""
    if not 0 <= found <= total:
        raise ValueError("found must lie between 0 and total")
    if total == 0:
        return None
    half = (1 - level) / 2
    lower = 0.0 if found == 0 else _solve(
        lambda p: _tail(total, p, found, total), half, True)
    upper = 1.0 if found == total else _solve(
        lambda p: _tail(total, p, 0, found), half, False)
    return lower, upper


def needed_without_a_miss(recall=0.95, level=0.95):
    """Known studies, all found, before the interval's lower limit reaches recall."""
    if not 0 < recall < 1:
        raise ValueError("recall must lie strictly between 0 and 1")
    return math.ceil(math.log((1 - level) / 2) / math.log(recall))


def digest(items):
    """Order-independent fingerprint of a list of identifiers."""
    return hashlib.sha256("\n".join(sorted(map(str, items))).encode()).hexdigest()


def spread(pmids, size):
    """Up to size identifiers in a fixed pseudo-random order, the same every time."""
    ranked = sorted(set(map(str, pmids)), key=lambda p: hashlib.sha256(p.encode()).hexdigest())
    return ranked[:size]


def hold_back(pmids, fraction):
    """Split known studies into (tuning, held_out), the same way every time."""
    if not 0 < fraction < 1:
        raise ValueError("the held-back fraction must lie strictly between 0 and 1")
    unique = list(dict.fromkeys(map(str, pmids)))
    count = round(len(unique) * fraction)
    if not 0 < count < len(unique):
        raise ValueError(f"{len(unique)} known studies are too few to hold back {fraction}")
    held = set(spread(unique, count))
    return [p for p in unique if p not in held], [p for p in unique if p in held]

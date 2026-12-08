"""Core statistics functions for tinystats."""

import math


def _validated(values):
    data = [float(v) for v in values]
    if not data:
        raise ValueError("at least one value is required")
    return data


def mean(values):
    data = _validated(values)
    return sum(data) / len(data)


def median(values):
    data = sorted(_validated(values))
    n = len(data)
    mid = n // 2
    if n % 2 == 1:
        return data[mid]
    return (data[mid - 1] + data[mid]) / 2.0


def variance(values, sample=False):
    data = _validated(values)
    if sample and len(data) < 2:
        raise ValueError("sample variance needs at least two values")
    mu = sum(data) / len(data)
    divisor = (len(data) - 1) if sample else len(data)
    return sum((x - mu) ** 2 for x in data) / divisor


def stdev(values, sample=False):
    return math.sqrt(variance(values, sample=sample))


def percentile(values, p):
    """Linear-interpolation percentile (like numpy's default 'linear')."""
    if not 0.0 <= p <= 100.0:
        raise ValueError("percentile must be between 0 and 100")
    data = sorted(_validated(values))
    if len(data) == 1:
        return data[0]
    rank = (p / 100.0) * (len(data) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return data[int(rank)]
    frac = rank - low
    return data[low] * (1.0 - frac) + data[high] * frac

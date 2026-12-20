"""Descriptive statistics, rolling windows and trend analysis."""
from __future__ import annotations

import math
from dataclasses import dataclass


def _values(readings_or_values):
    vals = []
    for item in readings_or_values:
        vals.append(float(item.value) if hasattr(item, "value") else float(item))
    return vals


def mean(values):
    vals = _values(values)
    return sum(vals) / len(vals) if vals else 0.0


def median(values):
    vals = sorted(_values(values))
    if not vals:
        return 0.0
    mid = len(vals) // 2
    if len(vals) % 2:
        return vals[mid]
    return (vals[mid - 1] + vals[mid]) / 2


def variance(values, sample=False):
    vals = _values(values)
    if len(vals) < 2:
        return 0.0
    m = mean(vals)
    denom = (len(vals) - 1) if sample else len(vals)
    return sum((v - m) ** 2 for v in vals) / denom


def stdev(values, sample=False):
    return math.sqrt(variance(values, sample=sample))


def percentile(values, pct):
    if not (0 <= pct <= 100):
        raise ValueError("pct must be between 0 and 100")
    vals = sorted(_values(values))
    if not vals:
        return 0.0
    if len(vals) == 1:
        return vals[0]
    rank = (pct / 100) * (len(vals) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return vals[int(rank)]
    return vals[low] + (vals[high] - vals[low]) * (rank - low)


def quartiles(values):
    return percentile(values, 25), median(values), percentile(values, 75)


def iqr(values):
    q1, _, q3 = quartiles(values)
    return q3 - q1


def zscore(value, values):
    vals = _values(values)
    sd = stdev(vals)
    if sd == 0:
        return 0.0
    return (float(value) - mean(vals)) / sd


@dataclass
class Summary:
    count: int
    minimum: float
    maximum: float
    mean: float
    median: float
    stdev: float
    p25: float
    p75: float
    p95: float
    total: float

    def to_dict(self):
        return {k: (round(v, 6) if isinstance(v, float) else v)
                for k, v in self.__dict__.items()}


def summarize(values) -> Summary:
    vals = _values(values)
    if not vals:
        return Summary(0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    return Summary(
        count=len(vals), minimum=min(vals), maximum=max(vals),
        mean=mean(vals), median=median(vals), stdev=stdev(vals),
        p25=percentile(vals, 25), p75=percentile(vals, 75),
        p95=percentile(vals, 95), total=sum(vals))


def rolling_mean(values, window):
    if window < 1:
        raise ValueError("window must be >= 1")
    vals = _values(values)
    return [mean(vals[max(0, i - window + 1):i + 1]) for i in range(len(vals))]


def exponential_moving_average(values, alpha=0.3):
    if not (0 < alpha <= 1):
        raise ValueError("alpha must be in (0, 1]")
    vals = _values(values)
    out, current = [], None
    for v in vals:
        current = v if current is None else alpha * v + (1 - alpha) * current
        out.append(current)
    return out


def linear_trend(values):
    """Least-squares slope/intercept over index; slope is per-sample change."""
    vals = _values(values)
    n = len(vals)
    if n < 2:
        return {"slope": 0.0, "intercept": vals[0] if vals else 0.0,
                "direction": "flat"}
    x_mean = (n - 1) / 2
    y_mean = mean(vals)
    denom = sum((i - x_mean) ** 2 for i in range(n))
    slope = sum((i - x_mean) * (v - y_mean) for i, v in enumerate(vals)) / denom
    intercept = y_mean - slope * x_mean
    direction = "rising" if slope > 1e-9 else "falling" if slope < -1e-9 else "flat"
    return {"slope": slope, "intercept": intercept, "direction": direction}


def correlation(xs, ys):
    x, y = _values(xs), _values(ys)
    if len(x) != len(y):
        raise ValueError("series must have equal length")
    if len(x) < 2:
        return 0.0
    mx, my = mean(x), mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return num / den if den else 0.0


def rate_of_change(readings):
    """Per-second change between consecutive timestamped readings."""
    ordered = sorted(readings, key=lambda r: r.timestamp)
    rates = []
    for prev, cur in zip(ordered, ordered[1:]):
        seconds = (cur.timestamp - prev.timestamp).total_seconds()
        rates.append((cur.value - prev.value) / seconds if seconds else 0.0)
    return rates

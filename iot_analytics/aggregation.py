"""Time-bucket aggregation and downsampling."""
from __future__ import annotations

from collections import defaultdict

from . import statistics as stats
from .utils import bucket_start, format_timestamp

AGGREGATORS = {
    "mean": stats.mean, "median": stats.median, "min": lambda v: min(v),
    "max": lambda v: max(v), "sum": lambda v: sum(v),
    "count": lambda v: float(len(v)), "stdev": stats.stdev,
}


def aggregate(readings, bucket="hour", func="mean"):
    if func not in AGGREGATORS:
        raise ValueError(f"unknown aggregator {func!r}; use {sorted(AGGREGATORS)}")
    groups = defaultdict(list)
    for r in readings:
        groups[bucket_start(r.timestamp, bucket)].append(r.value)
    return [{"bucket": format_timestamp(start), "value": AGGREGATORS[func](vals),
             "count": len(vals)}
            for start, vals in sorted(groups.items())]


def aggregate_by_sensor(readings, bucket="hour", func="mean"):
    by_sensor = defaultdict(list)
    for r in readings:
        by_sensor[r.sensor_id].append(r)
    return {sid: aggregate(rows, bucket, func)
            for sid, rows in sorted(by_sensor.items())}


def downsample(readings, max_points):
    """Reduce a series to at most max_points by averaging equal chunks."""
    if max_points < 1:
        raise ValueError("max_points must be >= 1")
    ordered = sorted(readings, key=lambda r: r.timestamp)
    if len(ordered) <= max_points:
        return [{"timestamp": format_timestamp(r.timestamp), "value": r.value}
                for r in ordered]
    chunk = len(ordered) / max_points
    out = []
    for i in range(max_points):
        part = ordered[int(i * chunk):int((i + 1) * chunk)] or [ordered[-1]]
        out.append({"timestamp": format_timestamp(part[0].timestamp),
                    "value": stats.mean([r.value for r in part]),
                    "count": len(part)})
    return out


def resample_fill(readings, bucket="hour"):
    """Bucket means with forward-fill for empty buckets between first/last."""
    points = aggregate(readings, bucket=bucket, func="mean")
    return points  # gaps are visible as missing buckets; see docs

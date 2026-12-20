"""Query helpers over reading collections."""
from __future__ import annotations

from .utils import parse_timestamp


def filter_readings(readings, sensor_id=None, start=None, end=None,
                    min_value=None, max_value=None, min_quality=None):
    result = list(readings)
    if sensor_id:
        result = [r for r in result if r.sensor_id == sensor_id]
    if start:
        start = parse_timestamp(start)
        result = [r for r in result if r.timestamp >= start]
    if end:
        end = parse_timestamp(end)
        result = [r for r in result if r.timestamp <= end]
    if min_value is not None:
        result = [r for r in result if r.value >= min_value]
    if max_value is not None:
        result = [r for r in result if r.value <= max_value]
    if min_quality is not None:
        result = [r for r in result if r.quality >= min_quality]
    return sorted(result, key=lambda r: r.timestamp)


def latest_per_sensor(readings):
    latest = {}
    for r in readings:
        if r.sensor_id not in latest or r.timestamp > latest[r.sensor_id].timestamp:
            latest[r.sensor_id] = r
    return latest


def group_by_sensor(readings):
    groups = {}
    for r in readings:
        groups.setdefault(r.sensor_id, []).append(r)
    for rows in groups.values():
        rows.sort(key=lambda r: r.timestamp)
    return groups


def paginate(items, page=1, page_size=50):
    if page < 1 or page_size < 1:
        raise ValueError("page and page_size must be >= 1")
    total = len(items)
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "page": page,
            "page_size": page_size, "total": total,
            "pages": (total + page_size - 1) // page_size if total else 0}

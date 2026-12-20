"""Anomaly detection: thresholds, z-score, IQR fences, stuck sensors, spikes."""
from __future__ import annotations

from dataclasses import dataclass

from . import statistics as stats


@dataclass
class Anomaly:
    sensor_id: str
    method: str
    value: float
    timestamp: object
    detail: str
    score: float = 0.0

    def to_dict(self):
        from .utils import format_timestamp
        return {"sensor_id": self.sensor_id, "method": self.method,
                "value": self.value,
                "timestamp": format_timestamp(self.timestamp),
                "detail": self.detail, "score": round(self.score, 4)}


def threshold_anomalies(readings, low=None, high=None):
    out = []
    for r in readings:
        if low is not None and r.value < low:
            out.append(Anomaly(r.sensor_id, "threshold", r.value, r.timestamp,
                               f"value {r.value} below {low}", low - r.value))
        elif high is not None and r.value > high:
            out.append(Anomaly(r.sensor_id, "threshold", r.value, r.timestamp,
                               f"value {r.value} above {high}", r.value - high))
    return out


def zscore_anomalies(readings, threshold=3.0):
    if len(readings) < 3:
        return []
    values = [r.value for r in readings]
    out = []
    for r in readings:
        z = stats.zscore(r.value, values)
        if abs(z) >= threshold:
            out.append(Anomaly(r.sensor_id, "zscore", r.value, r.timestamp,
                               f"z-score {z:.2f}", abs(z)))
    return out


def iqr_anomalies(readings, factor=1.5):
    if len(readings) < 4:
        return []
    values = [r.value for r in readings]
    q1, _, q3 = stats.quartiles(values)
    spread = q3 - q1
    low, high = q1 - factor * spread, q3 + factor * spread
    return [Anomaly(r.sensor_id, "iqr", r.value, r.timestamp,
                    f"outside IQR fence [{low:.3f}, {high:.3f}]",
                    max(low - r.value, r.value - high))
            for r in readings if r.value < low or r.value > high]


def spike_anomalies(readings, max_rate_per_second):
    ordered = sorted(readings, key=lambda r: r.timestamp)
    out = []
    for prev, cur in zip(ordered, ordered[1:]):
        seconds = (cur.timestamp - prev.timestamp).total_seconds()
        if seconds <= 0:
            continue
        rate = abs(cur.value - prev.value) / seconds
        if rate > max_rate_per_second:
            out.append(Anomaly(cur.sensor_id, "spike", cur.value, cur.timestamp,
                               f"rate {rate:.4f}/s exceeds {max_rate_per_second}/s",
                               rate))
    return out


def stuck_sensor(readings, min_run=5, tolerance=0.0):
    """Detect a run of (near-)identical consecutive values."""
    ordered = sorted(readings, key=lambda r: r.timestamp)
    if len(ordered) < min_run:
        return None
    run_start, run_len = 0, 1
    for i in range(1, len(ordered)):
        if abs(ordered[i].value - ordered[run_start].value) <= tolerance:
            run_len += 1
            if run_len >= min_run:
                r = ordered[i]
                return Anomaly(r.sensor_id, "stuck", r.value, r.timestamp,
                               f"{run_len} identical consecutive values",
                               float(run_len))
        else:
            run_start, run_len = i, 1
    return None


def detect_all(readings, low=None, high=None, z_threshold=3.0,
               max_rate=None, stuck_run=5):
    anomalies = []
    anomalies += threshold_anomalies(readings, low=low, high=high)
    anomalies += zscore_anomalies(readings, threshold=z_threshold)
    anomalies += iqr_anomalies(readings)
    if max_rate is not None:
        anomalies += spike_anomalies(readings, max_rate)
    stuck = stuck_sensor(readings, min_run=stuck_run)
    if stuck:
        anomalies.append(stuck)
    return sorted(anomalies, key=lambda a: a.timestamp)

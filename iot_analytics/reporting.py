"""Reporting: sensor health scores and text / Markdown / CSV / JSON reports."""
from __future__ import annotations

import csv
import io
import json
from datetime import timedelta

from . import statistics as stats
from .utils import clamp, format_timestamp, utcnow


def health_score(sensor, readings, now=None, expected_interval_seconds=300):
    """0-100 score from recency, quality, variance sanity and range checks."""
    if not readings:
        return {"sensor_id": sensor.sensor_id, "score": 0,
                "grade": "no-data", "reasons": ["no readings"]}
    now = now or utcnow()
    ordered = sorted(readings, key=lambda r: r.timestamp)
    reasons, score = [], 100.0
    age = (now - ordered[-1].timestamp).total_seconds()
    if age > expected_interval_seconds * 10:
        score -= 40; reasons.append(f"stale: last reading {int(age)}s ago")
    elif age > expected_interval_seconds * 2:
        score -= 15; reasons.append(f"delayed: last reading {int(age)}s ago")
    avg_quality = stats.mean([r.quality for r in ordered])
    if avg_quality < 0.8:
        score -= (0.8 - avg_quality) * 50
        reasons.append(f"low average quality {avg_quality:.2f}")
    out = sum(1 for r in ordered if not sensor.in_range(r.value))
    if out:
        penalty = min(30, 30 * out / len(ordered))
        score -= penalty
        reasons.append(f"{out}/{len(ordered)} readings out of valid range")
    if len(ordered) >= 5 and stats.stdev([r.value for r in ordered]) == 0:
        score -= 20; reasons.append("zero variance (possibly stuck)")
    score = round(clamp(score, 0, 100), 1)
    grade = ("excellent" if score >= 90 else "good" if score >= 75
             else "fair" if score >= 50 else "poor")
    return {"sensor_id": sensor.sensor_id, "score": score, "grade": grade,
            "reasons": reasons or ["healthy"]}


def sensor_report(sensor, readings):
    summary = stats.summarize(readings)
    trend = stats.linear_trend([r.value for r in
                                sorted(readings, key=lambda r: r.timestamp)])
    return {"sensor": sensor.to_dict(), "summary": summary.to_dict(),
            "trend": {k: (round(v, 6) if isinstance(v, float) else v)
                      for k, v in trend.items()},
            "health": health_score(sensor, readings)}


def fleet_report(registry, store, alert_engine=None):
    sensors = []
    for sensor in registry.list_sensors():
        readings = store.query(sensor_id=sensor.sensor_id)
        sensors.append(sensor_report(sensor, readings))
    report = {"generated_at": format_timestamp(utcnow()),
              "registry": registry.counts(),
              "total_readings": store.count(), "sensors": sensors}
    if alert_engine is not None:
        report["alerts"] = alert_engine.summary()
    return report


def render_markdown(report) -> str:
    lines = ["# IoT Sensor Analytics Report", "",
             f"Generated: {report['generated_at']}",
             f"Devices: {report['registry']['devices']}  |  "
             f"Sensors: {report['registry']['sensors']}  |  "
             f"Readings: {report['total_readings']}", "",
             "| Sensor | Type | Count | Mean | Min | Max | Health |",
             "|---|---|---|---|---|---|---|"]
    for entry in report["sensors"]:
        s, summ, health = entry["sensor"], entry["summary"], entry["health"]
        lines.append(
            f"| {s['sensor_id']} | {s['sensor_type']} | {summ['count']} | "
            f"{summ['mean']:.3f} | {summ['minimum']:.3f} | "
            f"{summ['maximum']:.3f} | {health['score']} ({health['grade']}) |")
    if "alerts" in report:
        a = report["alerts"]
        lines += ["", f"Alerts: {a['total']} total, "
                      f"{a['unresolved']} unresolved, "
                      f"by severity {a['by_severity']}"]
    return "\n".join(lines) + "\n"


def render_text(report) -> str:
    lines = ["IoT Sensor Analytics Report",
             f"Generated: {report['generated_at']}",
             f"Sensors: {report['registry']['sensors']}  "
             f"Readings: {report['total_readings']}"]
    for entry in report["sensors"]:
        s, summ = entry["sensor"], entry["summary"]
        lines.append(
            f"- {s['sensor_id']} ({s['sensor_type']}): n={summ['count']} "
            f"mean={summ['mean']:.3f} min={summ['minimum']:.3f} "
            f"max={summ['maximum']:.3f} health={entry['health']['score']}")
    return "\n".join(lines) + "\n"


def readings_to_csv(readings) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["sensor_id", "timestamp", "value", "quality"])
    for r in sorted(readings, key=lambda r: r.timestamp):
        writer.writerow([r.sensor_id, format_timestamp(r.timestamp),
                         r.value, r.quality])
    return buf.getvalue()


def report_to_json(report) -> str:
    return json.dumps(report, indent=2)

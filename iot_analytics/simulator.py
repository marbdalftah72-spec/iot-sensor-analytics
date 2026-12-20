"""Deterministic synthetic sensor data generator (seeded, reproducible)."""
from __future__ import annotations

import math
import random
from datetime import timedelta

from .models import Reading
from .utils import parse_timestamp

PROFILES = {
    "temperature": (22.0, 3.0), "humidity": (55.0, 10.0),
    "pressure": (1013.0, 5.0), "co2": (600.0, 120.0),
    "light": (400.0, 200.0), "voltage": (3.3, 0.05),
    "soil_moisture": (35.0, 8.0), "generic": (50.0, 10.0),
}


def generate(sensor_id, sensor_type="temperature", count=100,
             start="2026-01-01T00:00:00Z", interval_seconds=60, seed=42,
             anomaly_every=0):
    """Generate `count` readings: daily sine wave + seeded noise."""
    rng = random.Random(seed)
    base, amplitude = PROFILES.get(sensor_type, PROFILES["generic"])
    start_dt = parse_timestamp(start)
    readings = []
    for i in range(count):
        phase = 2 * math.pi * (i * interval_seconds) / 86400
        value = base + amplitude * math.sin(phase) + rng.gauss(0, amplitude * 0.05)
        if anomaly_every and i > 0 and i % anomaly_every == 0:
            value += amplitude * 6  # injected spike
        readings.append(Reading(
            sensor_id=sensor_id, value=round(value, 4),
            timestamp=start_dt + timedelta(seconds=i * interval_seconds),
            quality=round(rng.uniform(0.9, 1.0), 3)))
    return readings


def generate_fleet(sensor_specs, count=100, seed=42, **kwargs):
    """sensor_specs: list of (sensor_id, sensor_type)."""
    readings = []
    for idx, (sensor_id, sensor_type) in enumerate(sensor_specs):
        readings.extend(generate(sensor_id, sensor_type, count=count,
                                 seed=seed + idx, **kwargs))
    return sorted(readings, key=lambda r: r.timestamp)

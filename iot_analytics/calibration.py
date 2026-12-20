"""Sensor calibration: offset/gain and two-point calibration."""
from __future__ import annotations

from .exceptions import CalibrationError


def apply_calibration(raw, gain=1.0, offset=0.0):
    return raw * gain + offset


def two_point_calibration(raw_low, true_low, raw_high, true_high):
    """Return (gain, offset) mapping raw readings to true values."""
    if raw_high == raw_low:
        raise CalibrationError("raw calibration points must differ")
    gain = (true_high - true_low) / (raw_high - raw_low)
    offset = true_low - gain * raw_low
    return gain, offset


def calibrate_sensor(sensor, raw_low, true_low, raw_high, true_high):
    gain, offset = two_point_calibration(raw_low, true_low, raw_high, true_high)
    sensor.calibration_gain = gain
    sensor.calibration_offset = offset
    return sensor


def drift_estimate(readings, reference_value):
    """Mean signed error versus a known reference (drift indicator)."""
    if not readings:
        return 0.0
    return sum(r.value - reference_value for r in readings) / len(readings)


def calibration_report(sensor, sample_raw_values):
    return {
        "sensor_id": sensor.sensor_id, "gain": sensor.calibration_gain,
        "offset": sensor.calibration_offset,
        "samples": [{"raw": v, "calibrated": sensor.calibrate(v)}
                    for v in sample_raw_values],
    }

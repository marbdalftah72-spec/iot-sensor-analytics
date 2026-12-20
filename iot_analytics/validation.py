"""Input validation helpers shared by ingestion, API and CLI."""
from __future__ import annotations

import math

from .exceptions import ValidationError
from .models import Reading, SENSOR_TYPES
from .utils import is_valid_id, parse_timestamp


def require_id(value, field="id"):
    if not is_valid_id(value):
        raise ValidationError(f"invalid {field}: {value!r}")
    return value


def require_number(value, field="value", minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be numeric")
    value = float(value)
    if not math.isfinite(value):
        raise ValidationError(f"{field} must be finite")
    if minimum is not None and value < minimum:
        raise ValidationError(f"{field} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ValidationError(f"{field} must be <= {maximum}")
    return value


def validate_sensor_type(sensor_type):
    sensor_type = str(sensor_type).strip().lower()
    if sensor_type not in SENSOR_TYPES:
        raise ValidationError(f"unknown sensor_type: {sensor_type!r}")
    return sensor_type


def validate_reading_payload(data) -> Reading:
    """Validate a raw dict payload and return a Reading."""
    if not isinstance(data, dict):
        raise ValidationError("reading payload must be an object")
    if "timestamp" in data and data["timestamp"] is not None:
        try:
            parse_timestamp(data["timestamp"])
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
    return Reading.from_dict(data)


def validate_batch(payloads, max_batch=10000):
    if not isinstance(payloads, (list, tuple)):
        raise ValidationError("batch must be a list of readings")
    if len(payloads) > max_batch:
        raise ValidationError(f"batch too large: {len(payloads)} > {max_batch}")
    readings, errors = [], []
    for i, payload in enumerate(payloads):
        try:
            readings.append(validate_reading_payload(payload))
        except ValidationError as exc:
            errors.append({"index": i, "error": str(exc)})
    return readings, errors

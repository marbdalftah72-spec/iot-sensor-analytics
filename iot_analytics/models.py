"""Core domain models: devices, sensors, readings, alerts."""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum

from .exceptions import ValidationError
from .utils import parse_timestamp, format_timestamp, is_valid_id, utcnow

SENSOR_TYPES = {
    "temperature": "celsius", "humidity": "percent", "pressure": "hpa",
    "co2": "ppm", "light": "lux", "motion": "count", "voltage": "volt",
    "current": "ampere", "soil_moisture": "percent", "air_quality": "aqi",
    "vibration": "mm_s", "water_level": "metre", "generic": "unit",
}


class SensorStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    FAULTY = "faulty"


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Device:
    device_id: str
    name: str
    location: str = ""
    firmware: str = ""
    created_at: datetime = field(default_factory=utcnow)

    def __post_init__(self):
        if not is_valid_id(self.device_id):
            raise ValidationError(f"invalid device_id: {self.device_id!r}")
        if not str(self.name).strip():
            raise ValidationError("device name must not be empty")
        self.created_at = parse_timestamp(self.created_at)

    def to_dict(self):
        d = asdict(self)
        d["created_at"] = format_timestamp(self.created_at)
        return d


@dataclass
class Sensor:
    sensor_id: str
    device_id: str
    sensor_type: str
    unit: str = ""
    location: str = ""
    status: SensorStatus = SensorStatus.ACTIVE
    min_valid: float | None = None
    max_valid: float | None = None
    calibration_offset: float = 0.0
    calibration_gain: float = 1.0
    created_at: datetime = field(default_factory=utcnow)

    def __post_init__(self):
        if not is_valid_id(self.sensor_id):
            raise ValidationError(f"invalid sensor_id: {self.sensor_id!r}")
        if not is_valid_id(self.device_id):
            raise ValidationError(f"invalid device_id: {self.device_id!r}")
        self.sensor_type = str(self.sensor_type).strip().lower()
        if self.sensor_type not in SENSOR_TYPES:
            raise ValidationError(
                f"unknown sensor_type {self.sensor_type!r}; "
                f"known: {sorted(SENSOR_TYPES)}")
        if not self.unit:
            self.unit = SENSOR_TYPES[self.sensor_type]
        if isinstance(self.status, str):
            try:
                self.status = SensorStatus(self.status.lower())
            except ValueError as exc:
                raise ValidationError(f"invalid status: {self.status!r}") from exc
        if (self.min_valid is not None and self.max_valid is not None
                and self.min_valid > self.max_valid):
            raise ValidationError("min_valid must be <= max_valid")
        if not math.isfinite(self.calibration_gain) or self.calibration_gain == 0:
            raise ValidationError("calibration_gain must be finite and non-zero")
        self.created_at = parse_timestamp(self.created_at)

    def calibrate(self, raw: float) -> float:
        return raw * self.calibration_gain + self.calibration_offset

    def in_range(self, value: float) -> bool:
        if self.min_valid is not None and value < self.min_valid:
            return False
        if self.max_valid is not None and value > self.max_valid:
            return False
        return True

    def to_dict(self):
        d = asdict(self)
        d["status"] = self.status.value
        d["created_at"] = format_timestamp(self.created_at)
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Sensor":
        return cls(**{k: v for k, v in data.items()
                      if k in cls.__dataclass_fields__})


@dataclass
class Reading:
    sensor_id: str
    value: float
    timestamp: datetime = field(default_factory=utcnow)
    quality: float = 1.0  # 0..1 confidence
    reading_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        if not is_valid_id(self.sensor_id):
            raise ValidationError(f"invalid sensor_id: {self.sensor_id!r}")
        if isinstance(self.value, bool) or not isinstance(self.value, (int, float)):
            raise ValidationError("reading value must be numeric")
        self.value = float(self.value)
        if not math.isfinite(self.value):
            raise ValidationError("reading value must be finite")
        if not (0.0 <= float(self.quality) <= 1.0):
            raise ValidationError("quality must be between 0 and 1")
        self.quality = float(self.quality)
        self.timestamp = parse_timestamp(self.timestamp)
        if not isinstance(self.metadata, dict):
            raise ValidationError("metadata must be a dict")

    def to_dict(self):
        return {
            "reading_id": self.reading_id, "sensor_id": self.sensor_id,
            "value": self.value, "timestamp": format_timestamp(self.timestamp),
            "quality": self.quality, "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Reading":
        if not isinstance(data, dict):
            raise ValidationError("reading must be an object")
        missing = {"sensor_id", "value"} - set(data)
        if missing:
            raise ValidationError(f"reading missing fields: {sorted(missing)}")
        return cls(
            sensor_id=data["sensor_id"], value=data["value"],
            timestamp=data.get("timestamp", utcnow()),
            quality=data.get("quality", 1.0),
            reading_id=data.get("reading_id") or uuid.uuid4().hex[:16],
            metadata=data.get("metadata") or {},
        )


@dataclass
class Alert:
    sensor_id: str
    rule_name: str
    severity: Severity
    message: str
    value: float
    timestamp: datetime = field(default_factory=utcnow)
    alert_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    acknowledged: bool = False
    resolved: bool = False

    def __post_init__(self):
        if isinstance(self.severity, str):
            self.severity = Severity(self.severity.lower())
        self.timestamp = parse_timestamp(self.timestamp)

    def acknowledge(self):
        self.acknowledged = True
        return self

    def resolve(self):
        self.resolved = True
        self.acknowledged = True
        return self

    def to_dict(self):
        return {
            "alert_id": self.alert_id, "sensor_id": self.sensor_id,
            "rule_name": self.rule_name, "severity": self.severity.value,
            "message": self.message, "value": self.value,
            "timestamp": format_timestamp(self.timestamp),
            "acknowledged": self.acknowledged, "resolved": self.resolved,
        }

"""Ingestion: JSON / CSV / JSON-lines parsing, deduplication, quality gates."""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field

from .exceptions import IngestionError, ValidationError
from .models import Reading
from .validation import validate_batch


@dataclass
class IngestResult:
    accepted: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    duplicates: int = 0
    out_of_range: int = 0

    @property
    def accepted_count(self):
        return len(self.accepted)

    def to_dict(self):
        return {"accepted": len(self.accepted), "rejected": self.rejected,
                "duplicates": self.duplicates,
                "out_of_range": self.out_of_range}


def parse_json(text: str):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise IngestionError(f"invalid JSON: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("readings", [data])
    if not isinstance(data, list):
        raise IngestionError("JSON payload must be a list or {readings: [...]}")
    return data


def parse_json_lines(text: str):
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise IngestionError(f"invalid JSON on line {lineno}: {exc}") from exc
    return rows


def parse_csv(text: str):
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or "sensor_id" not in reader.fieldnames:
        raise IngestionError("CSV must have a header including sensor_id,value")
    rows = []
    for row in reader:
        item = {"sensor_id": row.get("sensor_id")}
        try:
            item["value"] = float(row.get("value"))
        except (TypeError, ValueError):
            item["value"] = row.get("value")  # validation will reject it
        if row.get("timestamp"):
            item["timestamp"] = row["timestamp"]
        if row.get("quality"):
            try:
                item["quality"] = float(row["quality"])
            except ValueError:
                pass
        rows.append(item)
    return rows


def deduplicate(readings):
    """Drop exact (sensor_id, timestamp, value) repeats, keep first."""
    seen, unique, dupes = set(), [], 0
    for r in readings:
        key = (r.sensor_id, r.timestamp.isoformat(), r.value)
        if key in seen:
            dupes += 1
            continue
        seen.add(key)
        unique.append(r)
    return unique, dupes


class Ingestor:
    """Validates readings against the registry and applies calibration."""

    def __init__(self, registry, store, min_quality=0.0, reject_out_of_range=False):
        self.registry = registry
        self.store = store
        self.min_quality = min_quality
        self.reject_out_of_range = reject_out_of_range

    def ingest_payloads(self, payloads) -> IngestResult:
        readings, errors = validate_batch(payloads)
        result = IngestResult(rejected=list(errors))
        prepared = []
        for reading in readings:
            if not self.registry.has_sensor(reading.sensor_id):
                result.rejected.append(
                    {"sensor_id": reading.sensor_id, "error": "unknown sensor"})
                continue
            sensor = self.registry.get_sensor(reading.sensor_id)
            if reading.quality < self.min_quality:
                result.rejected.append(
                    {"sensor_id": reading.sensor_id, "error": "quality too low"})
                continue
            calibrated = Reading(
                sensor_id=reading.sensor_id,
                value=sensor.calibrate(reading.value),
                timestamp=reading.timestamp, quality=reading.quality,
                reading_id=reading.reading_id, metadata=reading.metadata)
            if not sensor.in_range(calibrated.value):
                result.out_of_range += 1
                if self.reject_out_of_range:
                    result.rejected.append(
                        {"sensor_id": reading.sensor_id,
                         "error": "value out of valid range"})
                    continue
                calibrated.metadata = {**calibrated.metadata, "out_of_range": True}
            prepared.append(calibrated)
        prepared, dupes = deduplicate(prepared)
        result.duplicates = dupes
        if prepared:
            self.store.add_readings(prepared)
        result.accepted = prepared
        return result

    def ingest_text(self, text: str, fmt="json") -> IngestResult:
        parsers = {"json": parse_json, "jsonl": parse_json_lines, "csv": parse_csv}
        if fmt not in parsers:
            raise IngestionError(f"unknown format {fmt!r}; use {sorted(parsers)}")
        return self.ingest_payloads(parsers[fmt](text))

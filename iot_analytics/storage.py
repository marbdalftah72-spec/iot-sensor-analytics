"""Persistence: in-memory store and SQLite store (stdlib sqlite3)."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

from .exceptions import StorageError
from .models import Reading, Sensor, Device
from .utils import format_timestamp, parse_timestamp


class MemoryStore:
    """Simple in-memory reading store, useful for tests and demos."""

    def __init__(self):
        self._readings: list[Reading] = []

    def add_readings(self, readings):
        self._readings.extend(readings)
        return len(readings)

    def query(self, sensor_id=None, start=None, end=None, limit=None):
        result = list(self._readings)
        if sensor_id:
            result = [r for r in result if r.sensor_id == sensor_id]
        if start:
            start = parse_timestamp(start)
            result = [r for r in result if r.timestamp >= start]
        if end:
            end = parse_timestamp(end)
            result = [r for r in result if r.timestamp <= end]
        result.sort(key=lambda r: r.timestamp)
        return result[:limit] if limit else result

    def count(self, sensor_id=None):
        return len(self.query(sensor_id=sensor_id))

    def latest(self, sensor_id):
        rows = self.query(sensor_id=sensor_id)
        return rows[-1] if rows else None

    def delete_sensor_readings(self, sensor_id):
        before = len(self._readings)
        self._readings = [r for r in self._readings if r.sensor_id != sensor_id]
        return before - len(self._readings)

    def clear(self):
        self._readings.clear()

    def close(self):
        pass


class SQLiteStore:
    """Durable store for devices, sensors and readings."""

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS devices (
        device_id TEXT PRIMARY KEY, name TEXT, location TEXT,
        firmware TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS sensors (
        sensor_id TEXT PRIMARY KEY, device_id TEXT, sensor_type TEXT,
        unit TEXT, location TEXT, status TEXT, min_valid REAL,
        max_valid REAL, calibration_offset REAL, calibration_gain REAL,
        created_at TEXT);
    CREATE TABLE IF NOT EXISTS readings (
        reading_id TEXT PRIMARY KEY, sensor_id TEXT, value REAL,
        timestamp TEXT, quality REAL, metadata TEXT);
    CREATE INDEX IF NOT EXISTS idx_readings_sensor_time
        ON readings(sensor_id, timestamp);
    """

    def __init__(self, path=":memory:"):
        try:
            self._conn = sqlite3.connect(path)
            self._conn.row_factory = sqlite3.Row
            self._conn.executescript(self.SCHEMA)
            self._conn.commit()
        except sqlite3.Error as exc:
            raise StorageError(str(exc)) from exc
        self.path = path

    def save_device(self, device: Device):
        self._conn.execute(
            "INSERT OR REPLACE INTO devices VALUES (?,?,?,?,?)",
            (device.device_id, device.name, device.location,
             device.firmware, format_timestamp(device.created_at)))
        self._conn.commit()
        return device

    def save_sensor(self, sensor: Sensor):
        self._conn.execute(
            "INSERT OR REPLACE INTO sensors VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (sensor.sensor_id, sensor.device_id, sensor.sensor_type,
             sensor.unit, sensor.location, sensor.status.value,
             sensor.min_valid, sensor.max_valid, sensor.calibration_offset,
             sensor.calibration_gain, format_timestamp(sensor.created_at)))
        self._conn.commit()
        return sensor

    def load_sensors(self):
        rows = self._conn.execute("SELECT * FROM sensors").fetchall()
        return [Sensor(**dict(row)) for row in rows]

    def load_devices(self):
        rows = self._conn.execute("SELECT * FROM devices").fetchall()
        return [Device(**dict(row)) for row in rows]

    def add_readings(self, readings):
        rows = [(r.reading_id, r.sensor_id, r.value,
                 format_timestamp(r.timestamp), r.quality,
                 json.dumps(r.metadata)) for r in readings]
        self._conn.executemany(
            "INSERT OR IGNORE INTO readings VALUES (?,?,?,?,?,?)", rows)
        self._conn.commit()
        return len(rows)

    def query(self, sensor_id=None, start=None, end=None, limit=None):
        sql = "SELECT * FROM readings WHERE 1=1"
        params = []
        if sensor_id:
            sql += " AND sensor_id=?"; params.append(sensor_id)
        if start:
            sql += " AND timestamp>=?"; params.append(format_timestamp(parse_timestamp(start)))
        if end:
            sql += " AND timestamp<=?"; params.append(format_timestamp(parse_timestamp(end)))
        sql += " ORDER BY timestamp ASC"
        if limit:
            sql += " LIMIT ?"; params.append(int(limit))
        rows = self._conn.execute(sql, params).fetchall()
        return [Reading(sensor_id=r["sensor_id"], value=r["value"],
                         timestamp=r["timestamp"], quality=r["quality"],
                         reading_id=r["reading_id"],
                         metadata=json.loads(r["metadata"] or "{}"))
                for r in rows]

    def count(self, sensor_id=None):
        if sensor_id:
            row = self._conn.execute(
                "SELECT COUNT(*) c FROM readings WHERE sensor_id=?",
                (sensor_id,)).fetchone()
        else:
            row = self._conn.execute("SELECT COUNT(*) c FROM readings").fetchone()
        return row["c"]

    def latest(self, sensor_id):
        rows = self.query(sensor_id=sensor_id)
        return rows[-1] if rows else None

    def delete_sensor_readings(self, sensor_id):
        cur = self._conn.execute(
            "DELETE FROM readings WHERE sensor_id=?", (sensor_id,))
        self._conn.commit()
        return cur.rowcount

    def purge_before(self, cutoff: datetime):
        cur = self._conn.execute(
            "DELETE FROM readings WHERE timestamp<?",
            (format_timestamp(parse_timestamp(cutoff)),))
        self._conn.commit()
        return cur.rowcount

    def close(self):
        self._conn.close()

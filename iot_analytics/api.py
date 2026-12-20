"""API-like facade: one AnalyticsService wiring every subsystem together.

This is the primary programmatic interface. It mirrors a REST API shape
(register / ingest / query / aggregate / anomalies / alerts / report)
without requiring any web framework — stdlib only.
"""
from __future__ import annotations

from . import aggregation, anomaly, reporting, simulator, statistics as stats
from .alerts import AlertEngine, AlertRule
from .calibration import calibrate_sensor
from .config import Config
from .ingestion import Ingestor
from .models import Device, Sensor
from .query import filter_readings, latest_per_sensor, paginate
from .registry import Registry
from .storage import MemoryStore, SQLiteStore


class AnalyticsService:
    def __init__(self, config: Config | None = None, store=None):
        self.config = config or Config()
        self.registry = Registry()
        if store is not None:
            self.store = store
        elif self.config.db_path == ":memory:":
            self.store = MemoryStore()
        else:
            self.store = SQLiteStore(self.config.db_path)
        self.ingestor = Ingestor(
            self.registry, self.store, min_quality=self.config.min_quality,
            reject_out_of_range=self.config.reject_out_of_range)
        self.alerts = AlertEngine()

    # --- registry ------------------------------------------------------
    def register_device(self, device_id, name, location="", firmware=""):
        device = Device(device_id, name, location, firmware)
        self.registry.add_device(device)
        if isinstance(self.store, SQLiteStore):
            self.store.save_device(device)
        return device.to_dict()

    def register_sensor(self, sensor_id, device_id, sensor_type, **kwargs):
        sensor = Sensor(sensor_id, device_id, sensor_type, **kwargs)
        self.registry.add_sensor(sensor)
        if isinstance(self.store, SQLiteStore):
            self.store.save_sensor(sensor)
        return sensor.to_dict()

    def list_sensors(self, **filters):
        return [s.to_dict() for s in self.registry.list_sensors(**filters)]

    def list_devices(self):
        return [d.to_dict() for d in self.registry.list_devices()]

    def set_sensor_status(self, sensor_id, status):
        return self.registry.set_status(sensor_id, status).to_dict()

    def calibrate(self, sensor_id, raw_low, true_low, raw_high, true_high):
        sensor = calibrate_sensor(self.registry.get_sensor(sensor_id),
                                  raw_low, true_low, raw_high, true_high)
        return {"sensor_id": sensor_id, "gain": sensor.calibration_gain,
                "offset": sensor.calibration_offset}

    # --- ingestion -----------------------------------------------------
    def ingest(self, payloads, evaluate_alerts=True):
        result = self.ingestor.ingest_payloads(payloads)
        fired = self.alerts.evaluate(result.accepted) if evaluate_alerts else []
        out = result.to_dict()
        out["alerts_fired"] = [a.to_dict() for a in fired]
        return out

    def ingest_text(self, text, fmt="json", evaluate_alerts=True):
        result = self.ingestor.ingest_text(text, fmt)
        fired = self.alerts.evaluate(result.accepted) if evaluate_alerts else []
        out = result.to_dict()
        out["alerts_fired"] = [a.to_dict() for a in fired]
        return out

    def simulate(self, sensor_id, count=100, seed=42, anomaly_every=0, **kw):
        sensor = self.registry.get_sensor(sensor_id)
        readings = simulator.generate(
            sensor_id, sensor.sensor_type, count=count, seed=seed,
            anomaly_every=anomaly_every, **kw)
        return self.ingest([r.to_dict() for r in readings])

    # --- query / analytics ---------------------------------------------
    def readings(self, sensor_id=None, start=None, end=None, limit=None):
        rows = self.store.query(sensor_id=sensor_id, start=start, end=end)
        rows = filter_readings(rows)
        if limit:
            rows = rows[-int(limit):]
        return [r.to_dict() for r in rows]

    def readings_page(self, sensor_id=None, page=1, page_size=50):
        rows = self.store.query(sensor_id=sensor_id)
        result = paginate(rows, page=page, page_size=page_size)
        result["items"] = [r.to_dict() for r in result["items"]]
        return result

    def latest(self):
        rows = self.store.query()
        return {sid: r.to_dict() for sid, r in latest_per_sensor(rows).items()}

    def summary(self, sensor_id, start=None, end=None):
        self.registry.get_sensor(sensor_id)
        rows = self.store.query(sensor_id=sensor_id, start=start, end=end)
        return {"sensor_id": sensor_id,
                "summary": stats.summarize(rows).to_dict(),
                "trend": stats.linear_trend([r.value for r in rows])}

    def aggregate(self, sensor_id, bucket="hour", func="mean"):
        self.registry.get_sensor(sensor_id)
        rows = self.store.query(sensor_id=sensor_id)
        return aggregation.aggregate(rows, bucket=bucket, func=func)

    def downsample(self, sensor_id, max_points=100):
        rows = self.store.query(sensor_id=sensor_id)
        return aggregation.downsample(rows, max_points)

    def anomalies(self, sensor_id, max_rate=None):
        sensor = self.registry.get_sensor(sensor_id)
        rows = self.store.query(sensor_id=sensor_id)
        found = anomaly.detect_all(
            rows, low=sensor.min_valid, high=sensor.max_valid,
            z_threshold=self.config.z_threshold, max_rate=max_rate,
            stuck_run=self.config.stuck_run)
        return [a.to_dict() for a in found]

    def correlate(self, sensor_a, sensor_b):
        a = [r.value for r in self.store.query(sensor_id=sensor_a)]
        b = [r.value for r in self.store.query(sensor_id=sensor_b)]
        n = min(len(a), len(b))
        if n < 2:
            return {"sensor_a": sensor_a, "sensor_b": sensor_b,
                    "correlation": 0.0, "points": n}
        return {"sensor_a": sensor_a, "sensor_b": sensor_b,
                "correlation": round(stats.correlation(a[:n], b[:n]), 6),
                "points": n}

    # --- alerts ----------------------------------------------------------
    def add_alert_rule(self, name, sensor_id, operator, threshold,
                       severity="warning", cooldown_seconds=0):
        rule = AlertRule(name, sensor_id, operator, float(threshold),
                         severity=severity, cooldown_seconds=cooldown_seconds)
        self.alerts.add_rule(rule)
        return rule.to_dict()

    def list_alerts(self, **filters):
        return [a.to_dict() for a in self.alerts.list_alerts(**filters)]

    def acknowledge_alert(self, alert_id):
        return self.alerts.acknowledge(alert_id).to_dict()

    def resolve_alert(self, alert_id):
        return self.alerts.resolve(alert_id).to_dict()

    # --- reporting -------------------------------------------------------
    def report(self, fmt="dict"):
        data = reporting.fleet_report(self.registry, self.store, self.alerts)
        if fmt == "dict":
            return data
        if fmt == "markdown":
            return reporting.render_markdown(data)
        if fmt == "text":
            return reporting.render_text(data)
        if fmt == "json":
            return reporting.report_to_json(data)
        raise ValueError(f"unknown report format: {fmt!r}")

    def export_csv(self, sensor_id=None):
        return reporting.readings_to_csv(self.store.query(sensor_id=sensor_id))

    def health(self, sensor_id):
        sensor = self.registry.get_sensor(sensor_id)
        return reporting.health_score(
            sensor, self.store.query(sensor_id=sensor_id))

    def status(self):
        return {"registry": self.registry.counts(),
                "readings": self.store.count(),
                "alerts": self.alerts.summary(),
                "config": self.config.to_dict()}

    def close(self):
        self.store.close()

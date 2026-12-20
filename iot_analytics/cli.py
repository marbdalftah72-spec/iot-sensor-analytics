"""Command-line interface.

Examples:
  python -m iot_analytics demo
  python -m iot_analytics --db sensors.db add-device gw1 "Gateway 1"
  python -m iot_analytics --db sensors.db add-sensor temp1 gw1 temperature
  python -m iot_analytics --db sensors.db simulate temp1 --count 200
  python -m iot_analytics --db sensors.db summary temp1
  python -m iot_analytics --db sensors.db report --format markdown
"""
from __future__ import annotations

import argparse
import json
import sys

from .api import AnalyticsService
from .config import Config
from .exceptions import AnalyticsError


def _print(data):
    if isinstance(data, str):
        print(data, end="" if data.endswith("\n") else "\n")
    else:
        print(json.dumps(data, indent=2, default=str))


def build_parser():
    parser = argparse.ArgumentParser(prog="iot-analytics",
                                     description="IoT Sensor Analytics")
    parser.add_argument("--db", default=":memory:",
                        help="SQLite path (default: in-memory)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="run a self-contained demo fleet")

    p = sub.add_parser("add-device"); p.add_argument("device_id")
    p.add_argument("name"); p.add_argument("--location", default="")
    p = sub.add_parser("add-sensor"); p.add_argument("sensor_id")
    p.add_argument("device_id"); p.add_argument("sensor_type")
    p.add_argument("--location", default="")
    p.add_argument("--min-valid", type=float, default=None)
    p.add_argument("--max-valid", type=float, default=None)

    sub.add_parser("sensors")
    sub.add_parser("devices")
    sub.add_parser("status")
    sub.add_parser("latest")

    p = sub.add_parser("simulate"); p.add_argument("sensor_id")
    p.add_argument("--count", type=int, default=100)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--anomaly-every", type=int, default=0)

    p = sub.add_parser("ingest"); p.add_argument("file")
    p.add_argument("--format", choices=["json", "jsonl", "csv"], default="json")

    p = sub.add_parser("summary"); p.add_argument("sensor_id")
    p = sub.add_parser("anomalies"); p.add_argument("sensor_id")
    p.add_argument("--max-rate", type=float, default=None)
    p = sub.add_parser("aggregate"); p.add_argument("sensor_id")
    p.add_argument("--bucket", default="hour",
                   choices=["minute", "hour", "day", "week"])
    p.add_argument("--func", default="mean")
    p = sub.add_parser("health"); p.add_argument("sensor_id")
    p = sub.add_parser("report")
    p.add_argument("--format", default="markdown",
                   choices=["markdown", "text", "json"])
    p = sub.add_parser("export-csv"); p.add_argument("--sensor-id", default=None)
    p = sub.add_parser("add-rule"); p.add_argument("name")
    p.add_argument("sensor_id"); p.add_argument("operator")
    p.add_argument("threshold", type=float)
    p.add_argument("--severity", default="warning")
    sub.add_parser("alerts")
    return parser


def _load_registry(service):
    """Reload persisted devices/sensors when using a SQLite file."""
    from .storage import SQLiteStore
    if isinstance(service.store, SQLiteStore):
        for device in service.store.load_devices():
            if device.device_id not in [d.device_id for d in service.registry.list_devices()]:
                service.registry.add_device(device)
        for sensor in service.store.load_sensors():
            if not service.registry.has_sensor(sensor.sensor_id):
                service.registry.add_sensor(sensor)


def run_demo(service):
    service.register_device("gw1", "Gateway 1", location="building-a")
    service.register_sensor("temp1", "gw1", "temperature",
                            location="room-101", min_valid=-10, max_valid=50)
    service.register_sensor("hum1", "gw1", "humidity", location="room-101")
    service.register_sensor("co2-1", "gw1", "co2", location="room-101")
    service.add_alert_rule("temp-high", "temp1", ">", 26, severity="critical")
    for sid in ("temp1", "hum1", "co2-1"):
        service.simulate(sid, count=240, anomaly_every=80)
    print(service.report("markdown"))
    print("Anomalies (temp1):", len(service.anomalies("temp1")))
    print("Alerts:", service.status()["alerts"])
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    service = AnalyticsService(Config(db_path=args.db))
    try:
        _load_registry(service)
        cmd = args.command
        if cmd == "demo":
            return run_demo(service)
        elif cmd == "add-device":
            _print(service.register_device(args.device_id, args.name,
                                           location=args.location))
        elif cmd == "add-sensor":
            _print(service.register_sensor(
                args.sensor_id, args.device_id, args.sensor_type,
                location=args.location, min_valid=args.min_valid,
                max_valid=args.max_valid))
        elif cmd == "sensors":
            _print(service.list_sensors())
        elif cmd == "devices":
            _print(service.list_devices())
        elif cmd == "status":
            _print(service.status())
        elif cmd == "latest":
            _print(service.latest())
        elif cmd == "simulate":
            _print(service.simulate(args.sensor_id, count=args.count,
                                    seed=args.seed,
                                    anomaly_every=args.anomaly_every))
        elif cmd == "ingest":
            with open(args.file, encoding="utf-8") as fh:
                _print(service.ingest_text(fh.read(), fmt=args.format))
        elif cmd == "summary":
            _print(service.summary(args.sensor_id))
        elif cmd == "anomalies":
            _print(service.anomalies(args.sensor_id, max_rate=args.max_rate))
        elif cmd == "aggregate":
            _print(service.aggregate(args.sensor_id, bucket=args.bucket,
                                     func=args.func))
        elif cmd == "health":
            _print(service.health(args.sensor_id))
        elif cmd == "report":
            _print(service.report(args.format))
        elif cmd == "export-csv":
            print(service.export_csv(args.sensor_id), end="")
        elif cmd == "add-rule":
            _print(service.add_alert_rule(args.name, args.sensor_id,
                                          args.operator, args.threshold,
                                          severity=args.severity))
        elif cmd == "alerts":
            _print(service.list_alerts())
        return 0
    except (AnalyticsError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        service.close()


if __name__ == "__main__":
    raise SystemExit(main())

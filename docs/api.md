# API reference — `AnalyticsService`

```python
from iot_analytics import AnalyticsService, Config
svc = AnalyticsService(Config(db_path="sensors.db"))  # or in-memory default
```

## Registry
- `register_device(device_id, name, location="", firmware="") -> dict`
- `register_sensor(sensor_id, device_id, sensor_type, **kw) -> dict`
  kwargs: `unit, location, status, min_valid, max_valid,
  calibration_offset, calibration_gain`
- `list_devices()`, `list_sensors(device_id=, sensor_type=, status=, location=)`
- `set_sensor_status(sensor_id, status)`
- `calibrate(sensor_id, raw_low, true_low, raw_high, true_high)`

## Ingestion
- `ingest(payloads) -> {accepted, rejected, duplicates, out_of_range, alerts_fired}`
- `ingest_text(text, fmt="json"|"jsonl"|"csv")`
- `simulate(sensor_id, count=100, seed=42, anomaly_every=0)`

Reading payload: `{"sensor_id": str, "value": number,
"timestamp": ISO-8601|epoch (optional), "quality": 0..1 (optional),
"metadata": {...} (optional)}`

## Query & analytics
- `readings(sensor_id=, start=, end=, limit=)`, `readings_page(...)`, `latest()`
- `summary(sensor_id)` — count/min/max/mean/median/stdev/p25/p75/p95 + trend
- `aggregate(sensor_id, bucket="minute|hour|day|week", func="mean|median|min|max|sum|count|stdev")`
- `downsample(sensor_id, max_points)`, `anomalies(sensor_id, max_rate=)`
- `correlate(sensor_a, sensor_b)`, `health(sensor_id)`

## Alerts
- `add_alert_rule(name, sensor_id_or_"*", operator, threshold, severity=, cooldown_seconds=)`
- `list_alerts(sensor_id=, severity=, include_resolved=, since=)`
- `acknowledge_alert(alert_id)`, `resolve_alert(alert_id)`

## Reporting
- `report(fmt="dict"|"markdown"|"text"|"json")`
- `export_csv(sensor_id=None)`, `status()`, `close()`

## Config
`Config(db_path=":memory:", min_quality=0.0, reject_out_of_range=False,
max_batch=10000, z_threshold=3.0, stuck_run=5)` — also
`Config.from_dict`, `Config.from_file`, `Config.from_env` (`IOT_DB_PATH`,
`IOT_MIN_QUALITY`).

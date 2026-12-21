# IoT Sensor Analytics

A runnable **Python standard-library-only** platform for IoT sensor
fleets: device/sensor registry, multi-format ingestion with validation and
calibration, SQLite persistence, descriptive statistics, anomaly detection,
time-bucket aggregation, an alert-rules engine with cooldowns, health
scoring, reporting (Markdown / text / JSON / CSV), a deterministic data
simulator, an API-like service facade, and a CLI.

No third-party packages. No network access required. Python 3.10+.

## Quick start

```bash
cd project27-iot-sensor-analytics
python -m iot_analytics demo
```

The demo registers a gateway with temperature, humidity and CO2 sensors,
simulates 240 readings per sensor (with injected spikes), fires an alert
rule, and prints a Markdown fleet report.

## CLI usage (persistent SQLite)

```bash
python -m iot_analytics --db sensors.db add-device gw1 "Gateway 1" --location building-a
python -m iot_analytics --db sensors.db add-sensor temp1 gw1 temperature --min-valid -10 --max-valid 50
python -m iot_analytics --db sensors.db simulate temp1 --count 500 --anomaly-every 100
python -m iot_analytics --db sensors.db summary temp1
python -m iot_analytics --db sensors.db anomalies temp1
python -m iot_analytics --db sensors.db aggregate temp1 --bucket hour --func mean
python -m iot_analytics --db sensors.db health temp1
python -m iot_analytics --db sensors.db report --format markdown
python -m iot_analytics --db sensors.db export-csv --sensor-id temp1
python -m iot_analytics --db sensors.db ingest readings.json --format json
python -m iot_analytics --db sensors.db ingest readings.csv --format csv
python -m iot_analytics --db sensors.db status
```

## Python API

```python
from iot_analytics import AnalyticsService, Config

svc = AnalyticsService(Config(db_path="sensors.db"))
svc.register_device("gw1", "Gateway 1", location="building-a")
svc.register_sensor("temp1", "gw1", "temperature", min_valid=-10, max_valid=50)
svc.add_alert_rule("temp-high", "temp1", ">", 30, severity="critical")

result = svc.ingest([
    {"sensor_id": "temp1", "value": 21.4, "timestamp": "2026-01-01T08:00:00Z"},
    {"sensor_id": "temp1", "value": 31.2, "timestamp": "2026-01-01T08:05:00Z"},
])
print(result["accepted"], result["alerts_fired"])

print(svc.summary("temp1"))
print(svc.aggregate("temp1", bucket="hour", func="mean"))
print(svc.anomalies("temp1"))
print(svc.report("markdown"))
```

## Architecture

| Module | Responsibility |
|---|---|
| `models` | `Device`, `Sensor`, `Reading`, `Alert` dataclasses + validation |
| `registry` | Device/sensor registry, filtering, lifecycle |
| `ingestion` | JSON / JSONL / CSV parsing, dedup, quality & range gates, calibration on ingest |
| `storage` | In-memory store + SQLite store (devices, sensors, readings) |
| `statistics` | Mean/median/stdev/percentiles, rolling mean, EMA, trend, correlation |
| `anomaly` | Threshold, z-score, IQR-fence, spike-rate and stuck-sensor detection |
| `aggregation` | Minute/hour/day/week buckets, downsampling |
| `alerts` | Rule engine (`>`, `<`, `==`, …), wildcard sensors, cooldown, ack/resolve |
| `calibration` | Offset/gain and two-point calibration, drift estimation |
| `query` | Filtering, latest-per-sensor, grouping, pagination |
| `reporting` | Health scores, fleet reports (Markdown/text/JSON), CSV export |
| `simulator` | Deterministic seeded synthetic data with anomaly injection |
| `config` | Config from dict / JSON file / environment, with validation |
| `validation` | Shared payload validation |
| `api` | `AnalyticsService` facade wiring all subsystems |
| `cli` | argparse CLI (`python -m iot_analytics …`) |
| `utils`, `exceptions` | Time handling, ID checks, typed errors |

Sensor types: temperature, humidity, pressure, co2, light, motion, voltage,
current, soil_moisture, air_quality, vibration, water_level, generic —
each with a default unit.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Documentation

- [docs/architecture.md](docs/architecture.md) — subsystem design and data flow
- [docs/api.md](docs/api.md) — `AnalyticsService` reference
- [docs/cli.md](docs/cli.md) — CLI reference

## License

MIT — see [LICENSE](LICENSE).


---

## 🖼️ Project Snapshot

![IoT Sensor Analytics cover](https://capsule-render.vercel.app/api?type=waving&color=0:11998e,100:38ef7d&height=160&section=header&text=IoT%20Sensor%20Analytics&fontSize=38&fontColor=ffffff&animation=fadeIn)

![IoT Sensor Analytics repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=iot-sensor-analytics&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)

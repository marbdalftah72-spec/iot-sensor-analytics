# CLI reference

`python -m iot_analytics [--db PATH] <command> …`

Without `--db`, state is in-memory (useful for `demo`); with `--db sensors.db`
devices, sensors, readings and rules persist across invocations (SQLite).

| Command | Description |
|---|---|
| `demo` | Self-contained demo fleet + Markdown report |
| `add-device ID NAME [--location X]` | Register a gateway/device |
| `add-sensor ID DEVICE TYPE [--location X] [--min-valid N] [--max-valid N]` | Register a sensor |
| `devices` / `sensors` | List registry |
| `simulate SENSOR [--count N] [--seed N] [--anomaly-every N]` | Generate + ingest synthetic readings |
| `ingest FILE [--format json\|jsonl\|csv]` | Ingest a readings file |
| `summary SENSOR` | Descriptive statistics + trend |
| `anomalies SENSOR [--max-rate R]` | Threshold/z-score/IQR/spike/stuck detection |
| `aggregate SENSOR [--bucket hour] [--func mean]` | Time-bucket aggregation |
| `health SENSOR` | 0–100 health score with reasons |
| `latest` | Latest reading per sensor |
| `add-rule NAME SENSOR OP THRESHOLD [--severity S]` | Add an alert rule (`*` = all sensors) |
| `alerts` | List fired alerts |
| `report [--format markdown\|text\|json]` | Fleet report |
| `export-csv [--sensor-id ID]` | CSV export of readings |
| `status` | Registry counts, reading count, alert summary, config |

Exit code 0 on success, 1 on validation/not-found/IO errors (message on stderr).

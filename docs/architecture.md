# Architecture

## Data flow

```
payloads (JSON/JSONL/CSV/dicts)
  -> validation.validate_batch      (shape, numeric, finite, timestamps)
  -> Ingestor                       (known sensor? quality gate? calibration,
                                     valid-range flagging, deduplication)
  -> store (MemoryStore | SQLiteStore)
  -> AlertEngine.evaluate           (rules, wildcard, cooldown)
  -> analytics: statistics / anomaly / aggregation / reporting
  -> AnalyticsService facade  ->  CLI / user code
```

## Design decisions

- **Stdlib only.** `dataclasses`, `sqlite3`, `argparse`, `csv`, `json`,
  `statistics`-style math implemented directly. Zero install friction.
- **Calibration at ingest.** Raw values are converted once
  (`value * gain + offset`) so every downstream consumer sees true values.
- **Out-of-range readings are flagged, not silently dropped** (unless
  `Config.reject_out_of_range` is set): they carry `metadata.out_of_range`.
- **Deterministic simulator.** Seeded sine + Gaussian noise, so demos and
  tests are reproducible; `anomaly_every` injects spikes for detector tests.
- **Typed errors.** `ValidationError`, `NotFoundError`, `DuplicateError`,
  `IngestionError`, `StorageError`, `CalibrationError`, `ConfigurationError`
  all derive from `AnalyticsError`; the CLI maps them to exit code 1.
- **Persistence.** SQLite tables for devices, sensors and readings with an
  index on `(sensor_id, timestamp)`; the CLI reloads the registry from the
  database on each invocation, so separate CLI calls share state.

## Health score

0–100 per sensor, penalising staleness (age of latest reading vs expected
interval), low average quality, out-of-range fraction, and zero variance
(possible stuck sensor). Grades: excellent ≥90, good ≥75, fair ≥50, else poor.

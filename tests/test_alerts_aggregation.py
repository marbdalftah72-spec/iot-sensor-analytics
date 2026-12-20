import unittest
from datetime import timedelta
from iot_analytics.alerts import AlertEngine, AlertRule
from iot_analytics import aggregation
from iot_analytics.calibration import two_point_calibration, CalibrationError
from iot_analytics.models import Reading
from iot_analytics.query import filter_readings, paginate, latest_per_sensor
from iot_analytics.utils import parse_timestamp


def make(values, sensor="t1", step=3600):
    base = parse_timestamp("2026-01-01T00:00:00Z")
    return [Reading(sensor, v, timestamp=base + timedelta(seconds=i * step))
            for i, v in enumerate(values)]


class TestAlerts(unittest.TestCase):
    def test_rule_fires(self):
        engine = AlertEngine()
        engine.add_rule(AlertRule("hot", "t1", ">", 30, severity="critical"))
        fired = engine.evaluate(make([20, 35, 40]))
        self.assertEqual(len(fired), 2)
        self.assertEqual(engine.summary()["by_severity"]["critical"], 2)

    def test_wildcard_rule(self):
        engine = AlertEngine()
        engine.add_rule(AlertRule("any-hot", "*", ">", 30))
        self.assertEqual(len(engine.evaluate(make([35], sensor="other"))), 1)

    def test_cooldown(self):
        engine = AlertEngine()
        engine.add_rule(AlertRule("hot", "t1", ">", 30, cooldown_seconds=7200))
        fired = engine.evaluate(make([35, 36, 37], step=3600))
        self.assertEqual(len(fired), 2)  # t=0 and t=7200

    def test_acknowledge_resolve(self):
        engine = AlertEngine()
        engine.add_rule(AlertRule("hot", "t1", ">", 30))
        alert = engine.evaluate(make([35]))[0]
        engine.acknowledge(alert.alert_id)
        engine.resolve(alert.alert_id)
        self.assertEqual(engine.summary()["unresolved"], 0)

    def test_invalid_operator(self):
        with self.assertRaises(Exception):
            AlertRule("bad", "t1", "~=", 1)


class TestAggregation(unittest.TestCase):
    def test_hourly_mean(self):
        rows = make([10, 20, 30], step=1800)  # 00:00, 00:30, 01:00
        buckets = aggregation.aggregate(rows, bucket="hour", func="mean")
        self.assertEqual(len(buckets), 2)
        self.assertEqual(buckets[0]["value"], 15.0)

    def test_daily_count(self):
        buckets = aggregation.aggregate(make([1, 2, 3]), bucket="day", func="count")
        self.assertEqual(buckets[0]["value"], 3.0)

    def test_bad_aggregator(self):
        with self.assertRaises(ValueError):
            aggregation.aggregate(make([1]), func="mode")

    def test_downsample(self):
        points = aggregation.downsample(make(list(range(100)), step=60), 10)
        self.assertEqual(len(points), 10)

    def test_downsample_small(self):
        self.assertEqual(len(aggregation.downsample(make([1, 2]), 10)), 2)


class TestCalibrationQuery(unittest.TestCase):
    def test_two_point(self):
        gain, offset = two_point_calibration(0, 0, 100, 50)
        self.assertEqual((gain, offset), (0.5, 0.0))

    def test_two_point_bad(self):
        with self.assertRaises(CalibrationError):
            two_point_calibration(5, 0, 5, 10)

    def test_filter(self):
        rows = make([5, 15, 25])
        self.assertEqual(len(filter_readings(rows, min_value=10)), 2)

    def test_paginate(self):
        page = paginate(list(range(25)), page=2, page_size=10)
        self.assertEqual((len(page["items"]), page["pages"]), (10, 3))

    def test_latest_per_sensor(self):
        rows = make([1, 2]) + make([9], sensor="t2")
        latest = latest_per_sensor(rows)
        self.assertEqual(latest["t1"].value, 2)
        self.assertEqual(latest["t2"].value, 9)


if __name__ == "__main__":
    unittest.main()

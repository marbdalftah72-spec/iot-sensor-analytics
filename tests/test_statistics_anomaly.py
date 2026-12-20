import unittest
from datetime import timedelta
from iot_analytics import statistics as stats
from iot_analytics import anomaly
from iot_analytics.models import Reading
from iot_analytics.utils import parse_timestamp


def make_readings(values, sensor="t1", step=60):
    base = parse_timestamp("2026-01-01T00:00:00Z")
    return [Reading(sensor, v, timestamp=base + timedelta(seconds=i * step))
            for i, v in enumerate(values)]


class TestStatistics(unittest.TestCase):
    def test_mean_median(self):
        self.assertEqual(stats.mean([1, 2, 3]), 2.0)
        self.assertEqual(stats.median([1, 3, 2]), 2)
        self.assertEqual(stats.median([1, 2, 3, 4]), 2.5)

    def test_empty(self):
        self.assertEqual(stats.mean([]), 0.0)
        self.assertEqual(stats.summarize([]).count, 0)

    def test_stdev(self):
        self.assertAlmostEqual(stats.stdev([2, 2, 2]), 0.0)
        self.assertGreater(stats.stdev([1, 5, 9]), 0)

    def test_percentile(self):
        self.assertEqual(stats.percentile([0, 100], 50), 50.0)
        self.assertEqual(stats.percentile([5], 95), 5)

    def test_percentile_bad(self):
        with self.assertRaises(ValueError):
            stats.percentile([1], 101)

    def test_summarize(self):
        s = stats.summarize([10, 20, 30])
        self.assertEqual((s.count, s.minimum, s.maximum, s.total), (3, 10, 30, 60))

    def test_rolling_mean(self):
        self.assertEqual(stats.rolling_mean([1, 2, 3], 2), [1.0, 1.5, 2.5])

    def test_ema(self):
        out = stats.exponential_moving_average([10, 20], alpha=0.5)
        self.assertEqual(out, [10, 15.0])

    def test_trend_rising(self):
        self.assertEqual(stats.linear_trend([1, 2, 3, 4])["direction"], "rising")

    def test_trend_falling(self):
        self.assertEqual(stats.linear_trend([4, 3, 2, 1])["direction"], "falling")

    def test_correlation(self):
        self.assertAlmostEqual(stats.correlation([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertAlmostEqual(stats.correlation([1, 2, 3], [6, 4, 2]), -1.0)

    def test_zscore(self):
        self.assertEqual(stats.zscore(5, [5, 5, 5]), 0.0)


class TestAnomaly(unittest.TestCase):
    def test_threshold(self):
        found = anomaly.threshold_anomalies(make_readings([10, 99, 5]), high=50)
        self.assertEqual(len(found), 1)

    def test_zscore_anomaly(self):
        values = [10.0] * 20 + [100.0]
        found = anomaly.zscore_anomalies(make_readings(values), threshold=2.0)
        self.assertTrue(any(a.value == 100.0 for a in found))

    def test_iqr_anomaly(self):
        values = [10, 11, 10, 12, 11, 10, 11, 500]
        found = anomaly.iqr_anomalies(make_readings(values))
        self.assertEqual(len(found), 1)

    def test_spike(self):
        found = anomaly.spike_anomalies(make_readings([10, 10, 100]), 0.5)
        self.assertEqual(len(found), 1)

    def test_stuck(self):
        self.assertIsNotNone(anomaly.stuck_sensor(make_readings([7] * 6)))
        self.assertIsNone(anomaly.stuck_sensor(make_readings([1, 2, 3, 4, 5, 6])))

    def test_detect_all(self):
        found = anomaly.detect_all(make_readings([10] * 10 + [999]), high=50)
        self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()

import unittest
from iot_analytics.models import Device, Sensor, Reading, SensorStatus
from iot_analytics.registry import Registry
from iot_analytics.exceptions import ValidationError, DuplicateError, NotFoundError
from iot_analytics.utils import parse_timestamp, bucket_start, is_valid_id


class TestModels(unittest.TestCase):
    def test_device_ok(self):
        d = Device("gw1", "Gateway")
        self.assertEqual(d.to_dict()["device_id"], "gw1")

    def test_device_bad_id(self):
        with self.assertRaises(ValidationError):
            Device("bad id!", "x")

    def test_device_empty_name(self):
        with self.assertRaises(ValidationError):
            Device("gw1", "  ")

    def test_sensor_default_unit(self):
        s = Sensor("t1", "gw1", "temperature")
        self.assertEqual(s.unit, "celsius")

    def test_sensor_unknown_type(self):
        with self.assertRaises(ValidationError):
            Sensor("t1", "gw1", "telepathy")

    def test_sensor_bad_range(self):
        with self.assertRaises(ValidationError):
            Sensor("t1", "gw1", "temperature", min_valid=10, max_valid=5)

    def test_sensor_calibrate(self):
        s = Sensor("t1", "gw1", "temperature",
                   calibration_gain=2.0, calibration_offset=1.0)
        self.assertEqual(s.calibrate(10), 21.0)

    def test_sensor_in_range(self):
        s = Sensor("t1", "gw1", "humidity", min_valid=0, max_valid=100)
        self.assertTrue(s.in_range(50))
        self.assertFalse(s.in_range(101))

    def test_sensor_status_from_string(self):
        s = Sensor("t1", "gw1", "temperature", status="maintenance")
        self.assertEqual(s.status, SensorStatus.MAINTENANCE)

    def test_reading_ok(self):
        r = Reading("t1", 21.5, timestamp="2026-01-01T00:00:00Z")
        self.assertEqual(r.to_dict()["timestamp"], "2026-01-01T00:00:00Z")

    def test_reading_rejects_nan(self):
        with self.assertRaises(ValidationError):
            Reading("t1", float("nan"))

    def test_reading_rejects_bool(self):
        with self.assertRaises(ValidationError):
            Reading("t1", True)

    def test_reading_bad_quality(self):
        with self.assertRaises(ValidationError):
            Reading("t1", 1.0, quality=2.0)

    def test_reading_from_dict_missing(self):
        with self.assertRaises(ValidationError):
            Reading.from_dict({"sensor_id": "t1"})


class TestUtils(unittest.TestCase):
    def test_parse_epoch(self):
        self.assertEqual(parse_timestamp(0).year, 1970)

    def test_parse_z(self):
        self.assertEqual(parse_timestamp("2026-06-01T12:00:00Z").hour, 12)

    def test_parse_bad(self):
        with self.assertRaises(ValueError):
            parse_timestamp("not-a-date")

    def test_bucket_hour(self):
        dt = parse_timestamp("2026-01-01T13:45:30Z")
        self.assertEqual(bucket_start(dt, "hour").hour, 13)
        self.assertEqual(bucket_start(dt, "hour").minute, 0)

    def test_is_valid_id(self):
        self.assertTrue(is_valid_id("sensor-1_a"))
        self.assertFalse(is_valid_id(""))
        self.assertFalse(is_valid_id("has space"))


class TestRegistry(unittest.TestCase):
    def setUp(self):
        self.reg = Registry()
        self.reg.add_device(Device("gw1", "Gateway"))

    def test_add_and_get_sensor(self):
        self.reg.add_sensor(Sensor("t1", "gw1", "temperature"))
        self.assertEqual(self.reg.get_sensor("t1").sensor_type, "temperature")

    def test_duplicate_sensor(self):
        self.reg.add_sensor(Sensor("t1", "gw1", "temperature"))
        with self.assertRaises(DuplicateError):
            self.reg.add_sensor(Sensor("t1", "gw1", "temperature"))

    def test_sensor_unknown_device(self):
        with self.assertRaises(NotFoundError):
            self.reg.add_sensor(Sensor("t1", "nope", "temperature"))

    def test_auto_device(self):
        self.reg.add_sensor(Sensor("t1", "gw9", "temperature"), auto_device=True)
        self.assertTrue(self.reg.has_sensor("t1"))

    def test_filter_sensors(self):
        self.reg.add_sensor(Sensor("t1", "gw1", "temperature", location="room-a"))
        self.reg.add_sensor(Sensor("h1", "gw1", "humidity", location="room-b"))
        self.assertEqual(len(self.reg.list_sensors(sensor_type="humidity")), 1)
        self.assertEqual(len(self.reg.list_sensors(location="room-a")), 1)

    def test_remove_device_cascade(self):
        self.reg.add_sensor(Sensor("t1", "gw1", "temperature"))
        with self.assertRaises(DuplicateError):
            self.reg.remove_device("gw1")
        self.reg.remove_device("gw1", cascade=True)
        self.assertEqual(self.reg.counts()["sensors"], 0)

    def test_counts(self):
        self.reg.add_sensor(Sensor("t1", "gw1", "temperature"))
        counts = self.reg.counts()
        self.assertEqual(counts["devices"], 1)
        self.assertEqual(counts["by_type"]["temperature"], 1)


if __name__ == "__main__":
    unittest.main()

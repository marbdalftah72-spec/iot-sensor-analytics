import os
import tempfile
import unittest
from iot_analytics.ingestion import (parse_json, parse_csv, parse_json_lines,
                                     deduplicate, Ingestor)
from iot_analytics.models import Device, Sensor, Reading
from iot_analytics.registry import Registry
from iot_analytics.storage import MemoryStore, SQLiteStore
from iot_analytics.exceptions import IngestionError


def payload(sensor="t1", value=20.0, ts="2026-01-01T00:00:00Z"):
    return {"sensor_id": sensor, "value": value, "timestamp": ts}


class TestParsing(unittest.TestCase):
    def test_parse_json_list(self):
        self.assertEqual(len(parse_json('[{"sensor_id":"t1","value":1}]')), 1)

    def test_parse_json_wrapped(self):
        self.assertEqual(len(parse_json('{"readings":[{"sensor_id":"t1","value":1}]}')), 1)

    def test_parse_json_bad(self):
        with self.assertRaises(IngestionError):
            parse_json("{oops")

    def test_parse_csv(self):
        rows = parse_csv("sensor_id,value,timestamp\nt1,21.5,2026-01-01T00:00:00Z\n")
        self.assertEqual(rows[0]["value"], 21.5)

    def test_parse_csv_no_header(self):
        with self.assertRaises(IngestionError):
            parse_csv("t1,21.5\n")

    def test_parse_jsonl(self):
        rows = parse_json_lines('{"sensor_id":"t1","value":1}\n\n{"sensor_id":"t1","value":2}\n')
        self.assertEqual(len(rows), 2)

    def test_deduplicate(self):
        readings = [Reading.from_dict(payload()), Reading.from_dict(payload())]
        unique, dupes = deduplicate(readings)
        self.assertEqual((len(unique), dupes), (1, 1))


class TestIngestor(unittest.TestCase):
    def setUp(self):
        self.reg = Registry()
        self.reg.add_device(Device("gw1", "Gateway"))
        self.reg.add_sensor(Sensor("t1", "gw1", "temperature",
                                   min_valid=-10, max_valid=50))
        self.store = MemoryStore()
        self.ingestor = Ingestor(self.reg, self.store)

    def test_ingest_ok(self):
        result = self.ingestor.ingest_payloads([payload(), payload(value=21)])
        self.assertEqual(result.accepted_count, 2)
        self.assertEqual(self.store.count(), 2)

    def test_ingest_unknown_sensor_rejected(self):
        result = self.ingestor.ingest_payloads([payload(sensor="ghost")])
        self.assertEqual(result.accepted_count, 0)
        self.assertEqual(len(result.rejected), 1)

    def test_ingest_invalid_value_rejected(self):
        result = self.ingestor.ingest_payloads([payload(value="hot")])
        self.assertEqual(result.accepted_count, 0)

    def test_out_of_range_flagged(self):
        result = self.ingestor.ingest_payloads([payload(value=999)])
        self.assertEqual(result.out_of_range, 1)
        self.assertTrue(result.accepted[0].metadata["out_of_range"])

    def test_calibration_applied(self):
        self.reg.add_sensor(Sensor("t2", "gw1", "temperature",
                                   calibration_offset=5.0))
        result = self.ingestor.ingest_payloads([payload(sensor="t2", value=20)])
        self.assertEqual(result.accepted[0].value, 25.0)

    def test_ingest_text_csv(self):
        result = self.ingestor.ingest_text(
            "sensor_id,value,timestamp\nt1,22,2026-01-01T00:00:00Z\n", fmt="csv")
        self.assertEqual(result.accepted_count, 1)


class TestStorage(unittest.TestCase):
    def test_memory_query_filters(self):
        store = MemoryStore()
        store.add_readings([Reading.from_dict(payload(value=1)),
                            Reading.from_dict(payload(value=2, ts="2026-01-02T00:00:00Z"))])
        self.assertEqual(store.count("t1"), 2)
        self.assertEqual(store.latest("t1").value, 2)
        self.assertEqual(len(store.query(start="2026-01-02T00:00:00Z")), 1)

    def test_sqlite_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sensors.db")
            store = SQLiteStore(path)
            store.save_device(Device("gw1", "Gateway"))
            store.save_sensor(Sensor("t1", "gw1", "temperature"))
            store.add_readings([Reading.from_dict(payload())])
            store.close()
            reopened = SQLiteStore(path)
            self.assertEqual(reopened.count("t1"), 1)
            self.assertEqual(reopened.load_sensors()[0].sensor_id, "t1")
            self.assertEqual(reopened.load_devices()[0].device_id, "gw1")
            self.assertEqual(reopened.delete_sensor_readings("t1"), 1)
            reopened.close()


if __name__ == "__main__":
    unittest.main()

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from iot_analytics import AnalyticsService, Config
from iot_analytics.cli import main as cli_main
from iot_analytics.reporting import health_score
from iot_analytics.models import Sensor
from iot_analytics.simulator import generate, generate_fleet
from iot_analytics.exceptions import ConfigurationError


def make_service():
    svc = AnalyticsService()
    svc.register_device("gw1", "Gateway 1", location="building-a")
    svc.register_sensor("temp1", "gw1", "temperature", min_valid=-10, max_valid=50)
    svc.register_sensor("hum1", "gw1", "humidity")
    return svc


class TestService(unittest.TestCase):
    def test_end_to_end(self):
        svc = make_service()
        result = svc.simulate("temp1", count=120)
        self.assertEqual(result["accepted"], 120)
        summary = svc.summary("temp1")
        self.assertEqual(summary["summary"]["count"], 120)
        self.assertIn("direction", summary["trend"])

    def test_ingest_and_alerts(self):
        svc = make_service()
        svc.add_alert_rule("hot", "temp1", ">", 30, severity="critical")
        out = svc.ingest([{"sensor_id": "temp1", "value": 35,
                           "timestamp": "2026-01-01T00:00:00Z"}])
        self.assertEqual(len(out["alerts_fired"]), 1)
        self.assertEqual(len(svc.list_alerts(severity="critical")), 1)

    def test_report_formats(self):
        svc = make_service()
        svc.simulate("temp1", count=50)
        self.assertIn("temp1", svc.report("markdown"))
        self.assertIn("temp1", svc.report("text"))
        self.assertEqual(json.loads(svc.report("json"))["total_readings"], 50)
        self.assertEqual(svc.report("dict")["registry"]["sensors"], 2)

    def test_export_csv(self):
        svc = make_service()
        svc.simulate("temp1", count=5)
        csv_text = svc.export_csv("temp1")
        self.assertTrue(csv_text.startswith("sensor_id,timestamp,value,quality"))
        self.assertEqual(len(csv_text.strip().splitlines()), 6)

    def test_aggregate_and_downsample(self):
        svc = make_service()
        svc.simulate("temp1", count=180)
        self.assertTrue(svc.aggregate("temp1", bucket="hour"))
        self.assertEqual(len(svc.downsample("temp1", 20)), 20)

    def test_anomalies_and_health(self):
        svc = make_service()
        svc.simulate("temp1", count=100, anomaly_every=25)
        self.assertIsInstance(svc.anomalies("temp1"), list)
        self.assertIn("score", svc.health("temp1"))

    def test_correlate(self):
        svc = make_service()
        svc.simulate("temp1", count=50, seed=1)
        svc.simulate("hum1", count=50, seed=1)
        result = svc.correlate("temp1", "hum1")
        self.assertEqual(result["points"], 50)

    def test_calibrate_via_api(self):
        svc = make_service()
        out = svc.calibrate("temp1", 0, 0, 100, 90)
        self.assertAlmostEqual(out["gain"], 0.9)

    def test_status(self):
        svc = make_service()
        status = svc.status()
        self.assertEqual(status["registry"]["devices"], 1)

    def test_sqlite_backed_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = AnalyticsService(Config(db_path=os.path.join(tmp, "x.db")))
            svc.register_device("gw1", "Gateway")
            svc.register_sensor("temp1", "gw1", "temperature")
            svc.simulate("temp1", count=10)
            self.assertEqual(svc.status()["readings"], 10)
            svc.close()


class TestSimulatorConfigHealth(unittest.TestCase):
    def test_simulator_deterministic(self):
        a = [r.value for r in generate("t1", count=10, seed=7)]
        b = [r.value for r in generate("t1", count=10, seed=7)]
        self.assertEqual(a, b)

    def test_simulator_fleet(self):
        rows = generate_fleet([("t1", "temperature"), ("h1", "humidity")], count=10)
        self.assertEqual(len(rows), 20)

    def test_config_validation(self):
        with self.assertRaises(ConfigurationError):
            Config(min_quality=2.0)

    def test_config_from_dict_ignores_unknown(self):
        cfg = Config.from_dict({"min_quality": 0.5, "unknown": 1})
        self.assertEqual(cfg.min_quality, 0.5)

    def test_health_no_data(self):
        result = health_score(Sensor("t1", "gw1", "temperature"), [])
        self.assertEqual(result["score"], 0)


class TestCLI(unittest.TestCase):
    def test_demo_runs(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli_main(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("temp1", buf.getvalue())

    def test_cli_sqlite_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "cli.db")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(cli_main(["--db", db, "add-device", "gw1", "Gateway"]), 0)
                self.assertEqual(cli_main(["--db", db, "add-sensor", "temp1", "gw1", "temperature"]), 0)
                self.assertEqual(cli_main(["--db", db, "simulate", "temp1", "--count", "30"]), 0)
                self.assertEqual(cli_main(["--db", db, "summary", "temp1"]), 0)
            self.assertIn("count", buf.getvalue())


if __name__ == "__main__":
    unittest.main()

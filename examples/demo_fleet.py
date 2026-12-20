"""Runnable example: build a small fleet and print a report.

Run from the project root:  python examples/demo_fleet.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from iot_analytics import AnalyticsService


def main():
    svc = AnalyticsService()
    svc.register_device("gw1", "Gateway 1", location="building-a")
    for sensor_id, sensor_type in [("temp1", "temperature"),
                                   ("hum1", "humidity"),
                                   ("co2-1", "co2")]:
        svc.register_sensor(sensor_id, "gw1", sensor_type, location="room-101")
    svc.add_alert_rule("temp-high", "temp1", ">", 26, severity="critical")
    for sensor_id in ("temp1", "hum1", "co2-1"):
        svc.simulate(sensor_id, count=240, anomaly_every=80)
    print(svc.report("markdown"))
    print("temp1 anomalies:", len(svc.anomalies("temp1")))
    print("alerts:", svc.status()["alerts"])


if __name__ == "__main__":
    main()

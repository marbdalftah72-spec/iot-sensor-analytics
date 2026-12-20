"""Device and sensor registry."""
from __future__ import annotations

from .exceptions import DuplicateError, NotFoundError
from .models import Device, Sensor, SensorStatus


class Registry:
    def __init__(self):
        self._devices: dict[str, Device] = {}
        self._sensors: dict[str, Sensor] = {}

    # --- devices -------------------------------------------------------
    def add_device(self, device: Device, replace=False) -> Device:
        if device.device_id in self._devices and not replace:
            raise DuplicateError(f"device exists: {device.device_id}")
        self._devices[device.device_id] = device
        return device

    def get_device(self, device_id) -> Device:
        try:
            return self._devices[device_id]
        except KeyError:
            raise NotFoundError(f"device not found: {device_id}") from None

    def remove_device(self, device_id, cascade=False):
        self.get_device(device_id)
        attached = [s for s in self._sensors.values() if s.device_id == device_id]
        if attached and not cascade:
            raise DuplicateError(
                f"device {device_id} still has {len(attached)} sensors; "
                "pass cascade=True to remove them too")
        for sensor in attached:
            del self._sensors[sensor.sensor_id]
        del self._devices[device_id]

    def list_devices(self):
        return sorted(self._devices.values(), key=lambda d: d.device_id)

    # --- sensors -------------------------------------------------------
    def add_sensor(self, sensor: Sensor, replace=False, auto_device=False) -> Sensor:
        if sensor.sensor_id in self._sensors and not replace:
            raise DuplicateError(f"sensor exists: {sensor.sensor_id}")
        if sensor.device_id not in self._devices:
            if auto_device:
                self.add_device(Device(sensor.device_id, sensor.device_id))
            else:
                raise NotFoundError(f"device not found: {sensor.device_id}")
        self._sensors[sensor.sensor_id] = sensor
        return sensor

    def get_sensor(self, sensor_id) -> Sensor:
        try:
            return self._sensors[sensor_id]
        except KeyError:
            raise NotFoundError(f"sensor not found: {sensor_id}") from None

    def has_sensor(self, sensor_id) -> bool:
        return sensor_id in self._sensors

    def remove_sensor(self, sensor_id):
        self.get_sensor(sensor_id)
        del self._sensors[sensor_id]

    def list_sensors(self, device_id=None, sensor_type=None, status=None,
                     location=None):
        result = list(self._sensors.values())
        if device_id:
            result = [s for s in result if s.device_id == device_id]
        if sensor_type:
            result = [s for s in result if s.sensor_type == sensor_type.lower()]
        if status:
            wanted = SensorStatus(status.lower()) if isinstance(status, str) else status
            result = [s for s in result if s.status == wanted]
        if location:
            result = [s for s in result if location.lower() in s.location.lower()]
        return sorted(result, key=lambda s: s.sensor_id)

    def set_status(self, sensor_id, status) -> Sensor:
        sensor = self.get_sensor(sensor_id)
        sensor.status = (SensorStatus(status.lower())
                         if isinstance(status, str) else status)
        return sensor

    def counts(self):
        by_type, by_status = {}, {}
        for s in self._sensors.values():
            by_type[s.sensor_type] = by_type.get(s.sensor_type, 0) + 1
            by_status[s.status.value] = by_status.get(s.status.value, 0) + 1
        return {"devices": len(self._devices), "sensors": len(self._sensors),
                "by_type": by_type, "by_status": by_status}

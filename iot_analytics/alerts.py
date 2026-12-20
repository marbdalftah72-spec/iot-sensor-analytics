"""Alert rules engine with cooldown and lifecycle management."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from .exceptions import NotFoundError, ValidationError
from .models import Alert, Severity
from .utils import parse_timestamp

OPERATORS = {
    ">": lambda v, t: v > t, ">=": lambda v, t: v >= t,
    "<": lambda v, t: v < t, "<=": lambda v, t: v <= t,
    "==": lambda v, t: v == t, "!=": lambda v, t: v != t,
}


@dataclass
class AlertRule:
    name: str
    sensor_id: str  # exact id, or "*" for all sensors
    operator: str
    threshold: float
    severity: Severity = Severity.WARNING
    cooldown_seconds: int = 0
    enabled: bool = True

    def __post_init__(self):
        if not str(self.name).strip():
            raise ValidationError("rule name must not be empty")
        if self.operator not in OPERATORS:
            raise ValidationError(f"invalid operator {self.operator!r}")
        if isinstance(self.severity, str):
            self.severity = Severity(self.severity.lower())
        if self.cooldown_seconds < 0:
            raise ValidationError("cooldown_seconds must be >= 0")

    def matches(self, reading) -> bool:
        if not self.enabled:
            return False
        if self.sensor_id != "*" and self.sensor_id != reading.sensor_id:
            return False
        return OPERATORS[self.operator](reading.value, self.threshold)

    def to_dict(self):
        return {"name": self.name, "sensor_id": self.sensor_id,
                "operator": self.operator, "threshold": self.threshold,
                "severity": self.severity.value,
                "cooldown_seconds": self.cooldown_seconds,
                "enabled": self.enabled}


class AlertEngine:
    def __init__(self):
        self._rules: dict[str, AlertRule] = {}
        self._alerts: list[Alert] = []
        self._last_fired: dict[tuple, object] = {}

    def add_rule(self, rule: AlertRule) -> AlertRule:
        if rule.name in self._rules:
            raise ValidationError(f"rule exists: {rule.name}")
        self._rules[rule.name] = rule
        return rule

    def remove_rule(self, name):
        if name not in self._rules:
            raise NotFoundError(f"rule not found: {name}")
        del self._rules[name]

    def list_rules(self):
        return [self._rules[k] for k in sorted(self._rules)]

    def evaluate(self, readings):
        """Evaluate readings against all rules; returns newly fired alerts."""
        fired = []
        for reading in sorted(readings, key=lambda r: r.timestamp):
            for rule in self._rules.values():
                if not rule.matches(reading):
                    continue
                key = (rule.name, reading.sensor_id)
                last = self._last_fired.get(key)
                if (last is not None and rule.cooldown_seconds
                        and reading.timestamp - last
                        < timedelta(seconds=rule.cooldown_seconds)):
                    continue
                alert = Alert(
                    sensor_id=reading.sensor_id, rule_name=rule.name,
                    severity=rule.severity,
                    message=(f"{reading.sensor_id} value {reading.value} "
                             f"{rule.operator} {rule.threshold} "
                             f"(rule {rule.name})"),
                    value=reading.value, timestamp=reading.timestamp)
                self._alerts.append(alert)
                self._last_fired[key] = reading.timestamp
                fired.append(alert)
        return fired

    def list_alerts(self, sensor_id=None, severity=None,
                    include_resolved=True, since=None):
        result = list(self._alerts)
        if sensor_id:
            result = [a for a in result if a.sensor_id == sensor_id]
        if severity:
            wanted = Severity(severity.lower()) if isinstance(severity, str) else severity
            result = [a for a in result if a.severity == wanted]
        if not include_resolved:
            result = [a for a in result if not a.resolved]
        if since:
            since = parse_timestamp(since)
            result = [a for a in result if a.timestamp >= since]
        return sorted(result, key=lambda a: a.timestamp)

    def _get(self, alert_id) -> Alert:
        for alert in self._alerts:
            if alert.alert_id == alert_id:
                return alert
        raise NotFoundError(f"alert not found: {alert_id}")

    def acknowledge(self, alert_id):
        return self._get(alert_id).acknowledge()

    def resolve(self, alert_id):
        return self._get(alert_id).resolve()

    def summary(self):
        by_severity = {}
        for a in self._alerts:
            by_severity[a.severity.value] = by_severity.get(a.severity.value, 0) + 1
        return {"total": len(self._alerts), "by_severity": by_severity,
                "unresolved": sum(1 for a in self._alerts if not a.resolved),
                "unacknowledged": sum(1 for a in self._alerts if not a.acknowledged)}

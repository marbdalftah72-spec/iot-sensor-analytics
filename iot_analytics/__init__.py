"""IoT Sensor Analytics — stdlib-only sensor fleet analytics platform."""
from .api import AnalyticsService
from .config import Config
from .models import Alert, Device, Reading, Sensor, Severity, SensorStatus
from .exceptions import (AnalyticsError, ValidationError, NotFoundError,
                         DuplicateError, IngestionError)

__version__ = "1.0.0"
__all__ = ["AnalyticsService", "Config", "Alert", "Device", "Reading",
           "Sensor", "Severity", "SensorStatus", "AnalyticsError",
           "ValidationError", "NotFoundError", "DuplicateError",
           "IngestionError", "__version__"]

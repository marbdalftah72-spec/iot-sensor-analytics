"""Typed exceptions for the IoT Sensor Analytics platform."""


class AnalyticsError(Exception):
    """Base class for all platform errors."""


class ValidationError(AnalyticsError):
    """Raised when user-supplied data fails validation."""


class NotFoundError(AnalyticsError):
    """Raised when a requested entity does not exist."""


class DuplicateError(AnalyticsError):
    """Raised when registering an entity that already exists."""


class IngestionError(AnalyticsError):
    """Raised when a reading batch cannot be ingested."""


class StorageError(AnalyticsError):
    """Raised when persistence operations fail."""


class CalibrationError(AnalyticsError):
    """Raised for invalid calibration parameters."""


class ConfigurationError(AnalyticsError):
    """Raised for invalid configuration values."""

"""Configuration loading from dict / JSON file / environment."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .exceptions import ConfigurationError


@dataclass
class Config:
    db_path: str = ":memory:"
    min_quality: float = 0.0
    reject_out_of_range: bool = False
    max_batch: int = 10000
    z_threshold: float = 3.0
    stuck_run: int = 5

    def __post_init__(self):
        if not (0.0 <= self.min_quality <= 1.0):
            raise ConfigurationError("min_quality must be between 0 and 1")
        if self.max_batch < 1:
            raise ConfigurationError("max_batch must be >= 1")
        if self.z_threshold <= 0:
            raise ConfigurationError("z_threshold must be > 0")
        if self.stuck_run < 2:
            raise ConfigurationError("stuck_run must be >= 2")

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in dict(data).items()
                 if k in cls.__dataclass_fields__}
        return cls(**known)

    @classmethod
    def from_file(cls, path):
        try:
            with open(path, encoding="utf-8") as fh:
                return cls.from_dict(json.load(fh))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigurationError(f"cannot load config {path}: {exc}") from exc

    @classmethod
    def from_env(cls, prefix="IOT_"):
        data = {}
        if os.environ.get(prefix + "DB_PATH"):
            data["db_path"] = os.environ[prefix + "DB_PATH"]
        if os.environ.get(prefix + "MIN_QUALITY"):
            try:
                data["min_quality"] = float(os.environ[prefix + "MIN_QUALITY"])
            except ValueError as exc:
                raise ConfigurationError("IOT_MIN_QUALITY must be numeric") from exc
        return cls.from_dict(data)

    def to_dict(self):
        return dict(self.__dict__)

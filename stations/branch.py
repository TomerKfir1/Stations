"""Branch definitions for the station environment."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

DEFAULT_PORT = 5025
DEFAULT_TIMEOUT = 10.0


def normalize_name(name: str) -> str:
    """Normalize a human-written branch name into its canonical key.

    Spoken or typed names arrive in many shapes ("Midland Chambers SHY-4",
    "midland chambers shy4"); they all collapse to the same key.
    """
    key = name.strip().lower()
    key = re.sub(r"[\s\-.]+", "_", key)
    key = re.sub(r"_+", "_", key)
    return key.strip("_")


@dataclass(frozen=True)
class Branch:
    """A single addressable branch within a station."""

    name: str
    station: str
    host: str
    environment: str = "production"
    port: int = DEFAULT_PORT
    timeout: float = DEFAULT_TIMEOUT
    description: str = ""
    aliases: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Branch":
        missing = [key for key in ("name", "station", "host") if not data.get(key)]
        if missing:
            raise ValueError(f"branch definition is missing required keys: {', '.join(missing)}")
        return cls(
            name=normalize_name(data["name"]),
            station=data["station"],
            host=data["host"],
            environment=data.get("environment", "production"),
            port=int(data.get("port", DEFAULT_PORT)),
            timeout=float(data.get("timeout", DEFAULT_TIMEOUT)),
            description=data.get("description", ""),
            aliases=tuple(normalize_name(alias) for alias in data.get("aliases", ())),
        )

    @property
    def keys(self) -> tuple[str, ...]:
        """Every name this branch answers to."""
        return (self.name, *self.aliases)

    @property
    def endpoint(self) -> str:
        return f"{self.host}:{self.port}"

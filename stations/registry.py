"""Lookup of branches defined for the station environment."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterator

from .branch import Branch, normalize_name

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "stations.json"
CONFIG_ENV_VAR = "STATIONS_CONFIG"


class BranchNotFoundError(KeyError):
    """Raised when a branch name does not resolve to a known branch."""


class Registry:
    """An index of the branches available in the station environment."""

    def __init__(self, branches: list[Branch]):
        self._branches = branches
        self._by_key: dict[str, Branch] = {}
        for branch in branches:
            for key in branch.keys:
                existing = self._by_key.get(key)
                if existing is not None and existing.name != branch.name:
                    raise ValueError(
                        f"name {key!r} is claimed by both {existing.name!r} and {branch.name!r}"
                    )
                self._by_key[key] = branch

    @classmethod
    def load(cls, path: str | os.PathLike[str] | None = None) -> "Registry":
        """Load the registry from JSON.

        Resolution order: explicit ``path``, then ``$STATIONS_CONFIG``, then the
        bundled ``config/stations.json``.
        """
        resolved = Path(path or os.environ.get(CONFIG_ENV_VAR) or DEFAULT_CONFIG_PATH)
        if not resolved.is_file():
            raise FileNotFoundError(f"station config not found: {resolved}")
        data = json.loads(resolved.read_text(encoding="utf-8"))
        return cls([Branch.from_dict(entry) for entry in data.get("branches", [])])

    def get(self, name: str) -> Branch:
        """Resolve a branch by canonical name or alias."""
        key = normalize_name(name)
        try:
            return self._by_key[key]
        except KeyError:
            raise BranchNotFoundError(
                f"unknown branch {name!r} (resolved to {key!r}); "
                f"known branches: {', '.join(sorted(b.name for b in self._branches)) or 'none'}"
            ) from None

    def filter(self, *, environment: str | None = None, station: str | None = None) -> list[Branch]:
        return [
            branch
            for branch in self._branches
            if (environment is None or branch.environment == environment)
            and (station is None or branch.station == station)
        ]

    def __iter__(self) -> Iterator[Branch]:
        return iter(self._branches)

    def __len__(self) -> int:
        return len(self._branches)

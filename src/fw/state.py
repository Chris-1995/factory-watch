"""Kleiner JSON-Zustand zwischen den Ticks."""

from __future__ import annotations

import json
import os
from pathlib import Path


class State:
    def __init__(self, path: Path, data: dict | None = None):
        self.path = Path(path)
        self.data = data if data is not None else {"version": 1, "done": {}}

    @classmethod
    def load(cls, path: Path) -> "State":
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        if not isinstance(data, dict) or "done" not in data:
            data = {"version": 1, "done": {}}
        data.setdefault("done", {})
        return cls(Path(path), data)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def once(self, key: str) -> bool:
        """True beim ersten Mal, danach False. Der Schlüssel bleibt gespeichert."""
        if self.data["done"].get(key):
            return False
        self.data["done"][key] = True
        return True

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def set(self, key: str, value) -> None:
        self.data[key] = value

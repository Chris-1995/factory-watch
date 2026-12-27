"""Einstellungen: Vorgaben im Code, Überschreibungen in einer JSON-Datei."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class Config:
    repo: str = "Chris-1995/agent-everywhere"
    map_issue: int = 111
    factory_bin: str = "/home/pi/code/software-factory/bin/factory"
    factory_state: str = "~/.local/state/software-factory"
    state_file: str = "~/.local/state/factory-watch/state.json"
    log_dir: str = "~/.local/state/factory-watch/logs"
    telegram: str = "/home/pi/code/kanal/senden.py"
    aab_dir: str = "/mnt/oc-storage/agent-everywhere/aab"
    play_release: str = "/home/pi/.config/opencode/skills/play-console-release/scripts/play_release.py"
    checkout: str = "/home/pi/code/agent-everywhere"
    artifact: str = "agent-everywhere-release"
    max_starts_per_tick: int = 1
    max_merges_per_tick: int = 1
    stale_hours: int = 8
    digest_hour: int = 9
    label_not_ready: str = "factory:not-ready"

    def path(self, name: str) -> Path:
        return Path(os.path.expanduser(getattr(self, name)))


def load(path: str | Path | None = None) -> Config:
    """Vorgaben laden, dann optional eine JSON-Datei darüberlegen."""
    pfad = Path(os.path.expanduser(path or "~/.config/factory-watch/config.json"))
    werte: dict = {}
    if pfad.is_file():
        werte = json.loads(pfad.read_text(encoding="utf-8")) or {}
    bekannt = {f.name for f in fields(Config)}
    unbekannt = set(werte) - bekannt
    if unbekannt:
        raise ValueError(f"unbekannte Einstellung(en): {', '.join(sorted(unbekannt))}")
    return Config(**werte)

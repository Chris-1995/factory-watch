"""Die Software Factory: Läufe lesen und Befehle anstoßen."""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

TERMINAL = {"merged", "needs_human", "failed"}


def _dbus_env() -> dict[str, str]:
    env = dict(os.environ)
    if env.get("DBUS_SESSION_BUS_ADDRESS") and env.get("XDG_RUNTIME_DIR"):
        return env
    uid = os.getuid()
    runtime = env.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    env.setdefault("XDG_RUNTIME_DIR", runtime)
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={runtime}/bus")
    return env


def default_runner(cmd: list[str]):
    return subprocess.run(cmd, capture_output=True, text=True, env=_dbus_env())


@dataclass(frozen=True)
class Run:
    name: str
    status: str
    round: int
    pr_url: str
    reason: str
    failed_node: str
    issue_number: int | None
    mtime: float


def issue_number_from_name(name: str) -> int | None:
    tail = name.rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else None


POLICY_HINTS = ("exceed", "blocked path", "touches a blocked path")


def is_policy_stop(run: Run) -> bool:
    """Größen-Gate oder gesperrter Pfad: da hilft kein automatischer zweiter Versuch."""
    text = (run.reason or "").lower()
    return any(hint in text for hint in POLICY_HINTS)


def read_runs(state_dir: Path) -> list[Run]:
    runs = []
    for path in sorted(Path(state_dir).glob("runs/*/run.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        runs.append(Run(
            name=path.parent.name,
            status=str(data.get("status") or "?"),
            round=int(data.get("round") or 0),
            pr_url=str(data.get("pr_url") or ""),
            reason=str(data.get("error") or ""),
            failed_node=str(data.get("failed_node") or ""),
            issue_number=issue_number_from_name(path.parent.name),
            mtime=path.stat().st_mtime,
        ))
    return runs


class Factory:
    def __init__(self, binary: str, state_dir: Path, runner=default_runner, now=time.time):
        self.binary = binary
        self.state_dir = Path(state_dir)
        self.runner = runner
        self.now = now

    def runs(self) -> list[Run]:
        return read_runs(self.state_dir)

    def start_command(self, issue_url: str) -> list[str]:
        # batch --detach legt einen systemd-User-Unit an, der einen Neustart überlebt.
        return [self.binary, "batch", "--detach", issue_url]

    def act_command(self, verb: str, thread: str) -> list[str]:
        unit = f"fw-{verb}-{thread}-{int(self.now())}"
        return ["systemd-run", "--user", "--collect", f"--unit={unit}", self.binary, verb, thread]

    def _run(self, cmd: list[str], dry: bool) -> None:
        if dry:
            return
        proc = self.runner(cmd)
        # systemd-run antwortet sofort; ein Fehler hier ist ein Startfehler.
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout or "Start fehlgeschlagen").strip()[:400])

    def start(self, issue_url: str, dry: bool = False) -> None:
        self._run(self.start_command(issue_url), dry)

    def act(self, verb: str, thread: str, dry: bool = False) -> None:
        self._run(self.act_command(verb, thread), dry)

    def check(self, dry: bool = False) -> str:
        """Sync the factory's run files with its checkpoints; return its report."""
        cmd = [self.binary, "check"] + (["--dry-run"] if dry else [])
        try:
            proc = self.runner(cmd)
        except OSError:
            return ""
        return (proc.stdout or proc.stderr or "").strip()

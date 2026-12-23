"""Meldungen an den Besitzer. Heute Telegram, später die App."""

from __future__ import annotations

import subprocess
import sys


def default_runner(cmd: list[str]):
    return subprocess.run(cmd, capture_output=True, text=True)


class Notifier:
    def __init__(self, senden: str, runner=default_runner, dry: bool = False):
        self.senden = senden
        self.runner = runner
        self.dry = dry
        self.sent: list[str] = []

    def send(self, text: str) -> None:
        if self.dry:
            self.sent.append(text)
            return
        proc = self.runner([sys.executable, self.senden, "--text", text])
        if proc.returncode != 0:
            raise RuntimeError((proc.stderr or proc.stdout or "Telegram fehlgeschlagen").strip()[:300])
        self.sent.append(text)

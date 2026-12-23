"""Deploy: Gruppe abgeschlossen, AAB holen, Play Console, Link melden."""

from __future__ import annotations

import re
import sys
from pathlib import Path

LINK = re.compile(r"https://play\.google\.com/apps/internaltest/\d+")


def build_queue_numbers(map_body: str) -> list[int]:
    """Issue-Nummern aus dem Abschnitt „Build queue“ eines Map-Issues."""
    if "## Build queue" not in (map_body or ""):
        return []
    section = map_body.split("## Build queue", 1)[1].split("\n## ", 1)[0]
    return sorted({int(n) for n in re.findall(r"/issues/(\d+)", section)})


def group_complete(sub_issues: list[dict], queue: list[int], open_numbers: set[int]) -> tuple[bool, str]:
    open_children = [s for s in sub_issues if str(s.get("state", "")).lower() == "open"]
    if open_children:
        return False, f"{len(open_children)} Map-Ticket(s) offen"
    if not queue:
        return False, "keine Build-Queue in der Map"
    still_open = sorted(set(queue) & open_numbers)
    if still_open:
        return False, f"Build-Tickets offen: {still_open}"
    return True, "Map abgeschlossen"


def version_code(run_number: int, run_attempt: int) -> int:
    return int(run_number) * 1000 + int(run_attempt or 1)


def aab_path(aab_dir: Path, code: int, sha: str) -> Path:
    return Path(aab_dir) / f"{code}-{sha[:8]}"


def find_aab(folder: Path) -> Path | None:
    files = sorted(Path(folder).glob("*.aab"))
    return files[0] if files else None


def play_command(play_release: str, aab: Path) -> list[str]:
    return [sys.executable, play_release, "--aab", str(aab), "--no-telegram"]


def link_from_output(text: str) -> str:
    m = LINK.search(text or "")
    return m.group(0) if m else ""

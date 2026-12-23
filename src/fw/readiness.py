"""Pickbarkeit: darf dieses Issue ohne Rückfrage an die Factory?"""

from __future__ import annotations

import re
from dataclasses import dataclass

SKIP_LABELS = {"wayfinder:map", "factory:needs-human"}

QUESTION_HEADING = re.compile(
    r"^#{1,6}\s*(open questions?|questions?|offene fragen?|decisions?|entscheidungen?|zu klären|tbd)\b",
    re.IGNORECASE | re.MULTILINE,
)
PLACEHOLDER = re.compile(r"\b(TBD|TODO)\b")
OPEN_BOX = re.compile(r"^\s*[-*]\s*\[ \]", re.MULTILINE)
BLOCKED = re.compile(r"blocked by[^\n#]*#(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class Verdict:
    pickable: bool
    reason: str


def label_names(issue: dict) -> set[str]:
    names = set()
    for label in issue.get("labels") or []:
        names.add(label.get("name", "") if isinstance(label, dict) else str(label))
    return names


def assignee_names(issue: dict) -> list[str]:
    out = []
    for a in issue.get("assignees") or []:
        out.append(a.get("login", "") if isinstance(a, dict) else str(a))
    return [a for a in out if a]


def judge(issue: dict, open_numbers: set[int] | None = None, has_run: bool = False) -> Verdict:
    """Erstes zutreffendes Hindernis gewinnt; der Grund ist für den Bericht gedacht."""
    open_numbers = open_numbers or set()
    state = (issue.get("state") or "OPEN").upper()
    if state != "OPEN":
        return Verdict(False, "geschlossen")
    if assignee_names(issue):
        return Verdict(False, "zugewiesen")
    skip = label_names(issue) & SKIP_LABELS
    if skip:
        return Verdict(False, f"Label {sorted(skip)[0]}")
    if has_run:
        return Verdict(False, "hat schon einen Lauf")
    body = (issue.get("body") or "").strip()
    if len(body) < 120:
        return Verdict(False, "Rumpf zu dünn")
    if OPEN_BOX.search(body):
        return Verdict(False, "offene Checkbox im Text")
    m = QUESTION_HEADING.search(body)
    if m:
        return Verdict(False, f"offene Fragen: {m.group(0).strip()}")
    m = PLACEHOLDER.search(body)
    if m:
        return Verdict(False, f"Platzhalter {m.group(0)}")
    for number in BLOCKED.findall(body):
        if int(number) in open_numbers:
            return Verdict(False, f"blockiert durch #{number}")
    return Verdict(True, "pickbar")

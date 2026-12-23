"""Reihenfolge der Queue."""

from __future__ import annotations

from .readiness import label_names


def order(issues: list[dict]) -> list[dict]:
    """Bugs zuerst, dann priority: high, dann die älteste Nummer."""

    def key(issue: dict):
        labels = label_names(issue)
        return (
            0 if "bug" in labels else 1,
            0 if "priority: high" in labels else 1,
            int(issue.get("number") or 0),
        )

    return sorted(issues, key=key)

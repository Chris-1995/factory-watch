"""Kommandozeile: tick (Standard), status, explain."""

from __future__ import annotations

import argparse
import subprocess
import sys

from . import config
from .factory import Factory
from .github import GitHub
from .notify import Notifier, default_runner
from .queue import order
from .readiness import judge
from .state import State
from .tick import Watcher


def git_main_head(checkout: str):
    def head(_sha: str) -> str:
        subprocess.run(["git", "-C", checkout, "fetch", "-q", "origin", "main"],
                       capture_output=True, text=True)
        proc = subprocess.run(["git", "-C", checkout, "rev-parse", "origin/main"],
                              capture_output=True, text=True)
        return proc.stdout.strip()
    return head


def build(args):
    cfg = config.load()
    gh = GitHub(cfg.repo)
    factory = Factory(cfg.factory_bin, cfg.path("factory_state"))
    notifier = Notifier(cfg.telegram, dry=args.dry_run)
    state = State.load(cfg.path("state_file"))
    watcher = Watcher(
        cfg, gh, factory, notifier, state, dry=args.dry_run,
        main_head=git_main_head(cfg.checkout), play_runner=default_runner,
    )
    return cfg, gh, factory, watcher


def cmd_tick(args) -> int:
    _, _, _, watcher = build(args)
    summary = watcher.tick()
    for key, value in summary.items():
        if value not in ([], "", None):
            print(f"{key}: {value}")
    if all(v in ([], "", None) for v in summary.values()):
        print("nichts zu tun")
    return 0


def cmd_status(args) -> int:
    cfg, gh, factory, _ = build(args)
    issues = gh.open_issues()
    open_numbers = {int(i["number"]) for i in issues}
    runs = factory.runs()
    print(f"Repo {cfg.repo}: {len(issues)} offene Issues, {len(runs)} Läufe")
    kandidaten = [i for i in issues if judge(i, open_numbers, has_run=any(r.issue_number == int(i["number"]) for r in runs)).pickable]
    print(f"\nQueue ({len(kandidaten)}):")
    for issue in order(kandidaten):
        print(f"  #{issue['number']} {issue['title']}")
    print("\nLäufe (nicht beendet):")
    for run in runs:
        if run.status not in {"merged", "needs_human"}:
            print(f"  {run.name}: {run.status} · {run.pr_url}")
    return 0


def cmd_explain(args) -> int:
    cfg, gh, factory, _ = build(args)
    issues = gh.open_issues()
    open_numbers = {int(i["number"]) for i in issues}
    runs = factory.runs()
    for issue in order(issues):
        number = int(issue["number"])
        verdict = judge(issue, open_numbers, has_run=any(r.issue_number == number for r in runs))
        mark = "pickbar" if verdict.pickable else verdict.reason
        print(f"#{number:<4} {mark:<40} {issue['title'][:70]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory-watch", description="Beobachter für die Software Factory")
    parser.add_argument("--dry-run", action="store_true", help="nichts starten, senden oder schreiben")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("tick", help="ein Tick (Standard)")
    sub.add_parser("status", help="Queue und Läufe anzeigen")
    sub.add_parser("explain", help="je Issue: pickbar oder Grund")
    args = parser.parse_args(argv)
    if args.command in (None, "tick"):
        return cmd_tick(args)
    if args.command == "status":
        return cmd_status(args)
    if args.command == "explain":
        return cmd_explain(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())

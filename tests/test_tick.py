import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fw.config import Config
from fw.factory import Run
from fw.notify import Notifier
from fw.state import State
from fw.tick import Watcher

LANG = "y" * 140
NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def issue(number, title="Titel", labels=(), body=LANG):
    return {
        "number": number, "title": title, "body": body, "state": "OPEN",
        "labels": [{"name": n} for n in labels], "assignees": [],
    }


def run(name, status, number, mtime=None, reason="", pr_url="", failed_node="",
        verdict="", ci="", gate="", draft=False):
    return Run(
        name=name, status=status, round=1, pr_url=pr_url, reason=reason,
        failed_node=failed_node, issue_number=number,
        mtime=mtime if mtime is not None else NOW.timestamp(),
        verdict=verdict, ci=ci, gate=gate, draft=draft,
    )


class FakeGh:
    def __init__(self, issues=(), subs=(), map_body="", latest=None, detail=None):
        self.issues = list(issues)
        self.subs = list(subs)
        self.map_body = map_body
        self.latest = latest
        self.detail = detail or {}
        self.added = []
        self.removed = []

    def open_issues(self):
        return self.issues

    def sub_issues(self, number):
        return self.subs

    def issue(self, number):
        return {"number": number, "body": self.map_body}

    def latest_android_run(self):
        return self.latest

    def run_detail(self, run_id):
        return self.detail

    def download_artifact(self, run_id, artifact, dest):
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "app.aab").write_bytes(b"aab")

    def add_label(self, number, label):
        self.added.append((number, label))

    def remove_label(self, number, label):
        self.removed.append((number, label))


class FakeFactory:
    def __init__(self, runs=()):
        self._runs = list(runs)
        self.started = []
        self.acted = []

    def runs(self):
        return self._runs

    def start(self, url, dry=False):
        self.started.append(url)

    def act(self, verb, thread, dry=False):
        self.acted.append((verb, thread))

    def check(self, dry=False):
        return ""


def watcher(tmp, gh=None, factory=None, state=None, cfg=None, **kw):
    cfg = cfg or replace(Config(), digest_hour=23)
    notifier = Notifier("/unbenutzt", dry=True)
    state = state or State(Path(tmp) / "state.json", {"version": 1, "done": {}})
    w = Watcher(
        cfg, gh or FakeGh(), factory or FakeFactory(), notifier, state,
        now=NOW, dry=True, main_head=lambda sha: sha, **kw,
    )
    return w, notifier, state


class TickTest(unittest.TestCase):
    def test_starts_bug_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(issues=[issue(2), issue(5, labels=["bug"])], subs=[{"state": "open"}])
            factory = FakeFactory()
            w, notifier, _ = watcher(tmp, gh, factory)
            summary = w.tick()
            self.assertEqual(summary["started"], [5])
            self.assertEqual(factory.started, ["https://github.com/Chris-1995/agent-everywhere/issues/5"])
            self.assertFalse(any("Starte Issue" in m for m in notifier.sent))

    def test_no_start_while_a_run_is_in_flight(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(issues=[issue(2)], subs=[{"state": "open"}])
            factory = FakeFactory([run("x-2", "implemented", 2)])
            w, _, _ = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.started, [])

    def test_ready_run_does_not_block_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(issues=[issue(5, labels=["bug"])], subs=[{"state": "open"}])
            factory = FakeFactory([replace(run("x-5", "ready", 5), round=0)])
            w, _, _ = watcher(tmp, gh, factory)
            summary = w.tick()
            self.assertEqual(summary["started"], [5])
            self.assertEqual(factory.started, ["https://github.com/Chris-1995/agent-everywhere/issues/5"])

    def test_needs_human_retried_once_then_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            factory = FakeFactory([run("x-7", "needs_human", 7, reason="Konflikt")])
            w, notifier, _ = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.acted, [("continue", "x-7")])
            w.tick()
            self.assertEqual(len(factory.acted), 1)
            self.assertFalse(any("Wartet auf dich" in m for m in notifier.sent))

    def test_policy_stop_is_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            stop = run("x-5", "needs_human", 5, reason="500 changed lines exceed 200",
                       verdict="approve", ci="passed", gate="passed")
            factory = FakeFactory([stop])
            w, _, _ = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.acted, [("merge", "x-5")])
            w.tick()
            self.assertEqual(len(factory.acted), 1)

    def test_one_policy_stop_merge_per_tick(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            stops = [
                run("x-5", "needs_human", 5, reason="500 changed lines exceed 200",
                    verdict="approve", ci="passed", gate="passed"),
                run("x-6", "needs_human", 6, reason="300 changed lines exceed 200",
                    verdict="approve", ci="passed", gate="passed"),
            ]
            factory = FakeFactory(stops)
            w, _, _ = watcher(tmp, gh, factory)
            first = w.tick()
            self.assertEqual(first["merge_started"], [5])
            second = w.tick()
            self.assertEqual(second["merge_started"], [6])
            self.assertEqual(factory.acted, [("merge", "x-5"), ("merge", "x-6")])

    def test_size_reason_with_red_ci_is_not_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            stop = run("x-5", "needs_human", 5, reason="500 changed lines exceed 200",
                       verdict="approve", ci="failed", gate="")
            factory = FakeFactory([stop])
            w, _, _ = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.acted, [("continue", "x-5")])

    def test_blocked_path_is_not_a_policy_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            stop = run("x-5", "needs_human", 5, reason=".github/workflows/android.yml touches a blocked path (.github)",
                       verdict="approve", ci="passed", gate="passed")
            factory = FakeFactory([stop])
            w, _, _ = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.acted, [("continue", "x-5")])

    def test_old_needs_human_is_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            alt = NOW.timestamp() - 9 * 3600
            factory = FakeFactory([run("x-8", "needs_human", 8, mtime=alt, reason="alt")])
            w, _, state = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.acted, [])
            self.assertEqual(state.get("blocked_old"), ["#8"])

    def test_failed_run_is_retried_once_then_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            factory = FakeFactory([run("x-7", "failed", 7, reason="implementation failed: Model unavailable")])
            w, notifier, state = watcher(tmp, gh, factory)
            first = w.tick()
            self.assertEqual(factory.acted, [("retry", "x-7")])
            self.assertEqual(first["retried"], [("7", "retry")])
            second = w.tick()
            self.assertEqual(len(factory.acted), 1)
            self.assertEqual(second["blocked"], [7])

    def test_old_failed_run_is_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            alt = NOW.timestamp() - 9 * 3600
            factory = FakeFactory([run("x-8", "failed", 8, mtime=alt, reason="alt")])
            w, _, state = watcher(tmp, gh, factory)
            w.tick()
            self.assertEqual(factory.acted, [])
            self.assertEqual(state.get("blocked_old"), ["#8"])

    def test_failed_run_does_not_block_the_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(issues=[issue(3)], subs=[{"state": "open"}])
            factory = FakeFactory([run("x-2", "failed", 2, reason="x")])
            w, _, _ = watcher(tmp, gh, factory)
            summary = w.tick()
            self.assertEqual(summary["started"], [3])

    def test_stale_run_is_resumed_once_then_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            alt = NOW.timestamp() - 9 * 3600
            factory = FakeFactory([run("x-9", "pr_open", 9, mtime=alt)])
            w, _, state = watcher(tmp, gh, factory)
            first = w.tick()
            self.assertEqual(factory.acted, [("resume", "x-9")])
            self.assertEqual(first["stale"], ["x-9"])
            w.tick()
            self.assertEqual(len(factory.acted), 1)
            self.assertEqual(state.get("blocked_old"), ["#9"])

    def test_check_runs_before_reading_the_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            order = []

            class Ordered(FakeFactory):
                def check(self, dry=False):
                    order.append("check")
                    return ""

                def runs(self):
                    order.append("runs")
                    return []

            w, _, _ = watcher(tmp, FakeGh(subs=[{"state": "open"}]), Ordered())
            w.tick()
            self.assertEqual(order[:2], ["check", "runs"])

    def test_check_report_is_in_the_summary(self):
        with tempfile.TemporaryDirectory() as tmp:

            class Reporting(FakeFactory):
                def check(self, dry=False):
                    return "repaired x/run.json from the checkpoint"

            w, _, _ = watcher(tmp, FakeGh(subs=[{"state": "open"}]), Reporting())
            summary = w.tick()
            self.assertEqual(summary["check"], ["repaired x/run.json from the checkpoint"])

    def test_merged_is_reported_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            factory = FakeFactory([run("x-9", "merged", 9, pr_url="https://pr/1")])
            w, notifier, _ = watcher(tmp, gh, factory)
            s1 = w.tick()
            w.tick()
            self.assertEqual(sum(1 for m in notifier.sent if "Gemergt" in m), 0)
            self.assertEqual(s1["merged"], ["#9"])

    def test_checks_passed_merges_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(subs=[{"state": "open"}])
            factory = FakeFactory([run("x-4", "checks_passed", 4)])
            w, _, _ = watcher(tmp, gh, factory)
            w.tick()
            w.tick()
            self.assertEqual(factory.acted, [("merge", "x-4")])

    def test_idle_is_reported_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(issues=[], subs=[{"state": "open"}])
            w, notifier, _ = watcher(tmp, gh, FakeFactory())
            w.tick()
            w.tick()
            self.assertEqual(sum(1 for m in notifier.sent if "Queue leer" in m), 1)

    def test_deploy_when_map_is_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            sha = "a" * 40
            cfg = replace(
                Config(), digest_hour=23, aab_dir=str(Path(tmp) / "aab"), play_release="/play.py",
            )
            folder = Path(cfg.aab_dir) / f"7002-{sha[:8]}"
            folder.mkdir(parents=True)
            (folder / "app.aab").write_bytes(b"aab")
            gh = FakeGh(
                issues=[], subs=[],
                map_body="## Build queue\n- https://github.com/o/r/issues/1",
                latest={"databaseId": 1, "number": 7, "headSha": sha},
                detail={"run_attempt": 2},
            )
            plays = []

            def play(cmd):
                plays.append(cmd)
                return SimpleNamespace(
                    returncode=0,
                    stdout="Link: https://play.google.com/apps/internaltest/4701205619449038403",
                    stderr="",
                )

            w, notifier, state = watcher(tmp, gh, FakeFactory(), cfg=cfg, play_runner=play)
            w.dry = False
            summary = w.tick()
            self.assertEqual(summary["deployed"], 7002)
            self.assertEqual(state.get("deployed_sha"), sha)
            self.assertIn("--no-telegram", plays[0])
            self.assertTrue(any("internaltest" in m for m in notifier.sent))

    def test_no_deploy_while_map_has_open_tickets(self):
        with tempfile.TemporaryDirectory() as tmp:
            gh = FakeGh(
                issues=[issue(3)], subs=[{"state": "open"}],
                map_body="## Build queue\n- https://github.com/o/r/issues/1",
                latest={"databaseId": 1, "number": 7, "headSha": "a" * 40},
            )
            w, _, state = watcher(tmp, gh)
            w.tick()
            self.assertIsNone(state.get("deployed_sha"))


if __name__ == "__main__":
    unittest.main()

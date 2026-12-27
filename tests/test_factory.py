import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fw.factory import Factory, issue_number_from_name, read_runs


def write_run(root: Path, name: str, data: dict) -> None:
    folder = root / "runs" / name
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps(data), encoding="utf-8")


class RunsTest(unittest.TestCase):
    def test_read_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "Chris-1995__agent-everywhere-164", {
                "status": "checks_passed", "round": 5, "pr_url": "https://x/198",
                "issue_number": 164,
            })
            write_run(root, "Chris-1995__agent-everywhere-107", {
                "status": "needs_human", "round": 5, "error": "PR conflicts with main",
                "failed_node": "implement",
            })
            runs = read_runs(root)
            self.assertEqual(len(runs), 2)
            by_number = {r.issue_number: r for r in runs}
            self.assertEqual(by_number[164].status, "checks_passed")
            self.assertEqual(by_number[164].pr_url, "https://x/198")
            self.assertEqual(by_number[107].failed_node, "implement")
            self.assertIn("conflicts", by_number[107].reason)

    def test_issue_number_from_name(self):
        self.assertEqual(issue_number_from_name("Chris-1995__agent-everywhere-164"), 164)
        self.assertIsNone(issue_number_from_name("kaputt"))

    def test_commands(self):
        factory = Factory("/f", Path("/s"), now=lambda: 1000)
        self.assertEqual(factory.start_command("https://i/1"), ["/f", "batch", "--detach", "https://i/1"])
        self.assertEqual(
            factory.act_command("retry", "thread"),
            ["systemd-run", "--user", "--collect", "--unit=fw-retry-thread-1000", "/f", "retry", "thread"],
        )

    def test_policy_stop(self):
        from fw.factory import Run, is_policy_stop
        base = dict(name="x", status="needs_human", round=1, pr_url="", failed_node="",
                    issue_number=1, mtime=0, verdict="approve", ci="passed", gate="passed")
        self.assertTrue(is_policy_stop(Run(reason="500 changed lines exceed 200", **base)))
        self.assertTrue(is_policy_stop(Run(reason="9 changed lines exceed 200; 7 files exceed 5", **base)))
        self.assertTrue(is_policy_stop(Run(reason="500 changed lines exceed 200", **{**base, "gate": "skipped"})))
        self.assertFalse(is_policy_stop(Run(reason="PR conflicts with main", **base)))
        self.assertFalse(is_policy_stop(Run(reason="500 changed lines exceed 200", **{**base, "ci": "failed"})))
        self.assertFalse(is_policy_stop(Run(reason="500 changed lines exceed 200", **{**base, "verdict": "changes_requested"})))
        self.assertFalse(is_policy_stop(Run(reason="500 changed lines exceed 200", **{**base, "gate": "failed"})))
        self.assertFalse(is_policy_stop(Run(reason="500 changed lines exceed 200", **{**base, "draft": True})))
        self.assertFalse(is_policy_stop(Run(reason=".github/x touches a blocked path (.github)", **base)))


if __name__ == "__main__":
    unittest.main()

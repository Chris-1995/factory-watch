import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fw import deploy


class DeployTest(unittest.TestCase):
    def test_build_queue_numbers(self):
        body = "## Build queue\n- https://github.com/o/r/issues/12\n- https://github.com/o/r/issues/7\n\n## Notes\n- https://github.com/o/r/issues/99"
        self.assertEqual(deploy.build_queue_numbers(body), [7, 12])

    def test_no_queue(self):
        self.assertEqual(deploy.build_queue_numbers("nur Text"), [])

    def test_group_complete(self):
        self.assertEqual(
            deploy.group_complete([{"state": "closed"}], [1], set()),
            (True, "Map abgeschlossen"),
        )

    def test_group_with_open_child(self):
        ok, why = deploy.group_complete([{"state": "open"}], [1], set())
        self.assertFalse(ok)
        self.assertIn("Map-Ticket", why)

    def test_group_with_open_build_ticket(self):
        ok, why = deploy.group_complete([], [1, 2], {2})
        self.assertFalse(ok)
        self.assertIn("2", why)

    def test_empty_queue_is_not_a_group(self):
        self.assertFalse(deploy.group_complete([], [], set())[0])

    def test_version_code(self):
        self.assertEqual(deploy.version_code(247, 1), 247001)
        self.assertEqual(deploy.version_code(247, 2), 247002)

    def test_link_from_output(self):
        text = "Fertig. Link: https://play.google.com/apps/internaltest/4701205619449038403"
        self.assertEqual(deploy.link_from_output(text),
                         "https://play.google.com/apps/internaltest/4701205619449038403")
        self.assertEqual(deploy.link_from_output("nix"), "")


if __name__ == "__main__":
    unittest.main()

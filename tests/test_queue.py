import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fw.queue import order


def issue(number, labels=()):
    return {"number": number, "labels": [{"name": name} for name in labels]}


class OrderTest(unittest.TestCase):
    def test_bug_beats_priority_and_number(self):
        rows = order([issue(2), issue(5, ["priority: high"]), issue(9, ["bug"])])
        self.assertEqual([r["number"] for r in rows], [9, 5, 2])

    def test_priority_beats_number(self):
        rows = order([issue(2), issue(7, ["priority: high"])])
        self.assertEqual([r["number"] for r in rows], [7, 2])

    def test_number_orders_the_rest(self):
        rows = order([issue(30), issue(4), issue(12)])
        self.assertEqual([r["number"] for r in rows], [4, 12, 30])


if __name__ == "__main__":
    unittest.main()

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fw.state import State


class StateTest(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            state = State.load(path)
            self.assertTrue(state.once("a"))
            self.assertFalse(state.once("a"))
            state.set("x", 1)
            state.save()

            again = State.load(path)
            self.assertFalse(again.once("a"))
            self.assertEqual(again.get("x"), 1)

    def test_corrupt_file_starts_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text("kein json", encoding="utf-8")
            state = State.load(path)
            self.assertTrue(state.once("a"))


if __name__ == "__main__":
    unittest.main()

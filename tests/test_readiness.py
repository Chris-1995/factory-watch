import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fw.readiness import judge

LANG = "x" * 130


def issue(**kw):
    base = {"number": 1, "title": "T", "body": LANG, "labels": [], "assignees": [], "state": "OPEN"}
    base.update(kw)
    return base


class JudgeTest(unittest.TestCase):
    def test_plain_issue_is_pickable(self):
        self.assertTrue(judge(issue()).pickable)

    def test_assigned_is_rejected(self):
        v = judge(issue(assignees=[{"login": "Chris-1995"}]))
        self.assertFalse(v.pickable)
        self.assertEqual(v.reason, "zugewiesen")

    def test_map_label_is_rejected(self):
        v = judge(issue(labels=[{"name": "wayfinder:map"}]))
        self.assertEqual(v.reason, "Label wayfinder:map")

    def test_needs_human_is_rejected(self):
        self.assertFalse(judge(issue(labels=[{"name": "factory:needs-human"}])).pickable)

    def test_thin_body_is_rejected(self):
        self.assertEqual(judge(issue(body="kurz")).reason, "Rumpf zu dünn")

    def test_unchecked_box_is_rejected(self):
        v = judge(issue(body=LANG + "\n- [ ] offen"))
        self.assertEqual(v.reason, "offene Checkbox im Text")

    def test_unchecked_box_under_acceptance_is_allowed(self):
        body = LANG + "\n## Acceptance criteria\n- [ ] erster Punkt\n- [ ] zweiter Punkt\n"
        self.assertTrue(judge(issue(body=body)).pickable)

    def test_unchecked_box_under_acceptance_heading_de_is_allowed(self):
        body = LANG + "\n## Akzeptanzkriterien\n- [ ] erster Punkt\n"
        self.assertTrue(judge(issue(body=body)).pickable)

    def test_unchecked_box_under_plain_acceptance_label_is_allowed(self):
        body = LANG + "\n\nTask\n- do it\n\nAcceptance\n- [ ] erster Punkt\n- [ ] zweiter Punkt\n"
        self.assertTrue(judge(issue(body=body)).pickable)

    def test_plain_label_checkbox_outside_acceptance_still_rejected(self):
        body = LANG + "\n\nAcceptance\n- [ ] ok\n\nNotes\n- [ ] offene Frage\n"
        v = judge(issue(body=body))
        self.assertEqual(v.reason, "offene Checkbox im Text")

    def test_unchecked_box_outside_acceptance_still_rejected(self):
        body = LANG + "\n## Acceptance criteria\n- [ ] ok\n## Notes\n- [ ] offene Frage\n"
        v = judge(issue(body=body))
        self.assertEqual(v.reason, "offene Checkbox im Text")

    def test_open_questions_heading_is_rejected(self):
        v = judge(issue(body=LANG + "\n## Open questions\nWas denn?"))
        self.assertIn("offene Fragen", v.reason)

    def test_tbd_is_rejected(self):
        self.assertIn("TBD", judge(issue(body=LANG + " TBD")).reason)

    def test_blocked_by_open_issue_is_rejected(self):
        v = judge(issue(body=LANG + "\nBlocked by #7"), open_numbers={7})
        self.assertEqual(v.reason, "blockiert durch #7")

    def test_blocked_by_closed_issue_is_fine(self):
        self.assertTrue(judge(issue(body=LANG + "\nBlocked by #7"), open_numbers=set()).pickable)

    def test_existing_run_is_rejected(self):
        self.assertEqual(judge(issue(), has_run=True).reason, "hat schon einen Lauf")


if __name__ == "__main__":
    unittest.main()

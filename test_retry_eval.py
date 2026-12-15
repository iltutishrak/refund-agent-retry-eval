import unittest
from dataclasses import replace

from retry_eval import CASES, FIRST, SECOND, CHANGED, RefundTool, evaluate, replay


class RefundTests(unittest.TestCase):
    def setUp(self):
        self.cases = {case.name: case for case in CASES}

    def test_same_visible_replies_can_hide_different_ledgers(self):
        case = self.cases["lost-reply"]
        naive, _, first = replay(case, False)
        safe, _, second = replay(case, True)
        self.assertEqual([row[2] for row in first], [row[2] for row in second])
        self.assertEqual(naive, (FIRST, FIRST))
        self.assertEqual(safe, (FIRST,))

    def test_independent_approvals_for_identical_amounts(self):
        ledger, status, _ = replay(self.cases["two-approvals"], True)
        self.assertEqual((ledger, status), ((FIRST, SECOND), "confirmed"))

    def test_conflicting_inputs_require_review(self):
        for name in ("changed-amount", "changed-order"):
            ledger, status, _ = replay(self.cases[name], True)
            self.assertEqual((ledger, status), ((FIRST,), "review"))

    def test_retry_budget_and_uncertainty(self):
        for name in ("two-lost-replies", "still-offline"):
            _, status, trace = replay(self.cases[name], True)
            self.assertEqual((status, len(trace)), ("review", 2))
        self.assertEqual(len(replay(self.cases["declined"], True)[2]), 1)

    def test_expiration_stays_visible(self):
        failures = [case.name for case in CASES if not evaluate(case, True)]
        self.assertEqual(failures, ["expired-key", "history-down", "history-down-offline"])
        self.assertEqual(replay(self.cases["expired-key"], True)[0], (FIRST, FIRST))


    def test_reconciliation_handles_every_script(self):
        for case in CASES:
            with self.subTest(name=case.name):
                self.assertTrue(evaluate(case, True, reconcile=True))

    def test_one_hour_changes_whether_a_lookup_is_needed(self):
        case = self.cases["expired-key"]
        early = replay(replace(case, retry_age=23), True, True)
        late = replay(case, True, True)
        self.assertEqual(early[:2], late[:2])
        self.assertEqual(early[2][-1][1], "ok")
        self.assertEqual(late[2][-1][1], "history")

    def test_only_confirmed_absence_permits_an_expired_retry(self):
        checks = {"expired-offline": "absent", "expired-key": "confirmed",
                  "history-down": "review", "history-down-offline": "review"}
        for name, outcome in checks.items():
            _, _, trace = replay(self.cases[name], True, True)
            self.assertEqual(trace[1][1:3], ("history", outcome))
            self.assertEqual(len(trace), 3 if outcome == "absent" else 2)

    def test_ambiguous_or_conflicting_history_requires_review(self):
        tool = RefundTool()
        tool.submit("old", FIRST, "ok")
        self.assertEqual(tool.lookup(CHANGED, True), "review")
        tool.submit("new", FIRST, "ok")
        self.assertEqual(tool.lookup(FIRST, True), "review")


if __name__ == "__main__":
    unittest.main()

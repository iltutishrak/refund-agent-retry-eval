import unittest

from retry_eval import CASES, FIRST, SECOND, evaluate, replay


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
        self.assertEqual(failures, ["expired-key"])
        self.assertEqual(replay(self.cases["expired-key"], True)[0], (FIRST, FIRST))


if __name__ == "__main__":
    unittest.main()

import unittest
from grid_eval import scenarios, summarize
from retry_eval import replay

class GridEvaluationTests(unittest.TestCase):
    def test_grid_size_and_unique_names(self):
        cases = list(scenarios())
        self.assertEqual(len(cases), 64)
        self.assertEqual(len({case.name for case in cases}), 64)
    def test_reconciliation_grid_invariants(self):
        for case in scenarios():
            with self.subTest(case=case.name):
                ledger, status, _ = replay(case, True, True)
                self.assertLessEqual(len(ledger), 1)
                if status == "confirmed":
                    self.assertEqual(len(ledger), 1)
    def test_policy_tradeoffs_on_fixed_grid(self):
            fresh = summarize(False, False)
            stable = summarize(True, False)
            lookup = summarize(True, True)
            self.assertEqual([fresh["extra_postings"], stable["extra_postings"], lookup["extra_postings"]], [16, 8, 0])
            self.assertEqual([fresh["false_confirmations"], stable["false_confirmations"], lookup["false_confirmations"]], [8, 4, 0])
            self.assertEqual([fresh["review"], stable["review"], lookup["review"]], [32, 32, 36])
            self.assertEqual(lookup["declined_after_post"], 4)

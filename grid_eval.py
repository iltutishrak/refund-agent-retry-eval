"""Systematic synthetic timeout grid; no network calls or real payments."""
from collections import Counter
from itertools import product
from retry_eval import Case, FIRST, replay

FIRST_EVENTS = ("lost", "offline")
RETRY_EVENTS = ("ok", "lost", "offline", "declined")
AGES = (1, 23, 24, 25)
HISTORY = (True, False)
POLICIES = (("fresh key", False, False), ("approval key", True, False), ("lookup at expiry", True, True))

def scenarios():
    for first, second, age, available in product(FIRST_EVENTS, RETRY_EVENTS, AGES, HISTORY):
        name = f"{first}/{second}/age={age}/history={available}"
        yield Case(name, (FIRST,), (first, second), (), retry_age=age, history_available=available)

def summarize(stable, reconcile):
    totals = Counter()
    for case in scenarios():
        ledger, status, _ = replay(case, stable, reconcile)
        count = len(ledger)
        totals["cases"] += 1
        totals["extra_postings"] += max(0, count - 1)
        totals["confirmed_once"] += status == "confirmed" and count == 1
        totals["false_confirmations"] += status == "confirmed" and count != 1
        totals["declined_after_post"] += status == "declined" and count > 0
        totals["review"] += status == "review"
        totals["review_with_post"] += status == "review" and count == 1
        totals["review_without_post"] += status == "review" and count == 0
        totals["declined_without_post"] += status == "declined" and count == 0
    return totals

if __name__ == "__main__":
    for label, stable, reconcile in POLICIES:
        print(label, dict(summarize(stable, reconcile)))
        
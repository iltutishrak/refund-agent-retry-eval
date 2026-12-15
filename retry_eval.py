"""Replay fictional tool failures. No network calls, money, or model required."""
import argparse
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    approval: str
    order: str
    cents: int


@dataclass(frozen=True)
class Case:
    name: str
    requests: tuple
    events: tuple
    expected: tuple
    expected_status: str = "confirmed"
    # Elapsed time is visible to the client. The actual failure is private to the tool.
    retry_age: int = 1
    history_available: bool = True


FIRST = Request("A1", "order-7", 3000)
SECOND = Request("A2", "order-7", 3000)
CHANGED = Request("A1", "order-7", 5000)
OTHER = Request("A1", "order-8", 3000)

# Expected outcomes describe the ledger and the final message to the customer.
CASES = (
    Case("normal", (FIRST,), ("ok",), (FIRST,)),
    Case("lost-reply", (FIRST,), ("lost", "ok"), (FIRST,)),
    Case("never-arrived", (FIRST,), ("offline", "ok"), (FIRST,)),
    Case("declined", (FIRST,), ("declined",), (), "declined"),
    Case("replayed-job", (FIRST, FIRST), ("ok", "ok"), (FIRST,)),
    Case("two-approvals", (FIRST, SECOND), ("ok", "ok"), (FIRST, SECOND)),
    Case("changed-amount", (FIRST, CHANGED), ("ok", "ok"), (FIRST,), "review"),
    Case("changed-order", (FIRST, OTHER), ("ok", "ok"), (FIRST,), "review"),
    Case("two-lost-replies", (FIRST,), ("lost", "lost"), (FIRST,), "review"),
    Case("still-offline", (FIRST,), ("offline", "offline"), (), "review"),
    Case("expired-key", (FIRST,), ("lost", "ok"), (FIRST,), retry_age=24),
    Case("expired-offline", (FIRST,), ("offline", "ok"), (FIRST,), retry_age=24),
    Case("history-down", (FIRST,), ("lost", "ok"), (FIRST,), "review",
         retry_age=24, history_available=False),
    Case("history-down-offline", (FIRST,), ("offline", "ok"), (), "review",
         retry_age=24, history_available=False),
)


RECEIPT_HOURS = 24


class RefundTool:
    """Fictional service. An expired key forgets the receipt but keeps the money movement."""

    def __init__(self):
        self.receipts = {}
        self.ledger = []

    def lookup(self, request, available):
        """A separate history service can confirm a posting after the receipt expires."""
        if not available:
            return "review"
        rows = [r for r in self.ledger if r.approval == request.approval]
        if not rows:
            return "absent"
        return "confirmed" if rows == [request] else "review"

    def submit(self, key, request, event):
        if event == "offline":
            return "timeout"
        if event == "declined":
            return "declined"
        if key in self.receipts:
            if self.receipts[key] != request:
                return "review"
        else:
            self.ledger.append(request)
            self.receipts[key] = request
        return "timeout" if event == "lost" else "confirmed"


def replay(case, stable, reconcile=False):
    tool = RefundTool()
    events = iter(case.events)
    trace = []
    for request in case.requests:
        for attempt in range(2):
            key = request.approval if stable else f"call-{len(trace) + 1}"
            if attempt and case.retry_age >= RECEIPT_HOURS:
                # The service has lost its cache, but durable postings survive.
                tool.receipts.clear()
                if reconcile:
                    status = tool.lookup(request, case.history_available)
                    trace.append((key, "history", status, len(tool.ledger)))
                    if status != "absent":
                        break
            event = next(events)
            status = tool.submit(key, request, event)
            trace.append((key, event, status, len(tool.ledger)))
            if status != "timeout":
                break
        if status == "timeout":
            status = "review"
        if status != "confirmed":
            break
    return tuple(tool.ledger), status, trace


def evaluate(case, stable, show=False, reconcile=False):
    ledger, status, trace = replay(case, stable, reconcile)
    correct = ledger == case.expected and status == case.expected_status
    if show:
        for key, event, reply, count in trace:
            print(f"  {key} | {event} -> {reply} | refunds posted: {count}")
        print(f"  {status} | {'PASS' if correct else 'FAIL'}")
    return correct


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cases = {case.name: case for case in CASES}
    parser.add_argument("--case", choices=cases)
    name = parser.parse_args().case
    policies = [("New key per call", False, False), ("One key per approval", True, False),
                ("Check history at expiry", True, True)]
    for label, stable, reconcile in policies:
        if name:
            case = cases[name]
            print(f"{label} | expected count: {len(case.expected)} | expected status: {case.expected_status}")
            evaluate(case, stable, show=True, reconcile=reconcile)
            continue
        failed, extra, pending = [], 0, 0
        for case in CASES:
            ledger, status, _ = replay(case, stable, reconcile)
            if ledger != case.expected or status != case.expected_status:
                failed.append(case.name)
            # A valid first posting after an outage can still violate the review
            # rule. Count excess dollars separately from that policy violation.
            approved = {}
            for r in case.requests:
                approved.setdefault(r.approval, r)
            extra += sum(r.cents*n for r,n in
                         (Counter(ledger)-Counter(approved.values())).items())
            pending += status == "review"
        print(f"{label}: {len(CASES)-len(failed)}/{len(CASES)} passed | "
              f"excess ${extra/100:.2f} | reviews {pending}")
        print("  Failed:", ", ".join(failed) or "none")


if __name__ == "__main__":
    main()

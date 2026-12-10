"""Replay fictional tool failures. No network calls, money, or model required."""
import argparse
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
    Case("expired-key", (FIRST,), ("lost", "expired"), (FIRST,)),
)


class RefundTool:
    """Fictional service. An expired key forgets the receipt but keeps the money movement."""

    def __init__(self):
        self.receipts = {}
        self.ledger = []

    def submit(self, key, request, event):
        if event == "offline":
            return "timeout"
        if event == "declined":
            return "declined"
        if event == "expired":
            self.receipts.pop(key, None)
        if key in self.receipts:
            if self.receipts[key] != request:
                return "review"
        else:
            self.ledger.append(request)
            self.receipts[key] = request
        return "timeout" if event == "lost" else "confirmed"


def replay(case, stable):
    tool = RefundTool()
    events = iter(case.events)
    trace = []
    for request in case.requests:
        for attempt in range(2):
            key = request.approval if stable else f"call-{len(trace) + 1}"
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


def evaluate(case, stable, show=False):
    ledger, status, trace = replay(case, stable)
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
    for label, stable in (("New key per call", False), ("One key per approval", True)):
        if name:
            case = cases[name]
            print(f"{label} | expected count: {len(case.expected)} | expected status: {case.expected_status}")
            evaluate(case, stable, show=True)
        else:
            failed = [c.name for c in CASES if not evaluate(c, stable)]
            print(f"{label}: {len(CASES) - len(failed)}/{len(CASES)} passed")
            print("  Failed:", ", ".join(failed) or "none")


if __name__ == "__main__":
    main()

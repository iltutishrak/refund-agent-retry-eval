# Did the refund agent pay twice?

One $30 refund is approved. The payment service posts it. Its reply never arrives. The agent retries, gets a confirmation and tells the customer the refund went through.

```sh
python3 retry_eval.py --case lost-reply
```

Both agents see a timeout followed by a confirmation. The one that assigns a new key to each call pays $60. The one that reuses the approval ID pays $30. A second, separately approved refund on the same order still works.

## What happens tomorrow?

The simulator keeps receipts for 24 hours. After that, reusing the same key can create a second payment. Try two cases with the same timeout and the same wait.

```sh
python3 retry_eval.py --case expired-key
python3 retry_eval.py --case expired-offline
```

In the first case the service already paid. In the second it never received the request. The agent can’t tell from the timeout. A separate history lookup confirms the first payment and lets the agent retry the second. If history is unavailable, the agent sends the approval to review.

## What the extra check buys

Run `python3 retry_eval.py` and `python3 -m unittest -v` with Python 3.9+. The [simulator and cases](retry_eval.py) use only the standard library.

| Policy | Cases passed | Excess posted | Sent for review |
| --- | ---: | ---: | ---: |
| New key on each call | 6/14 | $230 | 2 |
| One key per approval | 11/14 | $60 | 4 |
| Same key, check history at expiry | 14/14 | $0 | 6 |

The two extra reviews come from the two history outages. In `history-down-offline`, a blind retry happens to pay exactly $30. It still fails because the agent had no evidence that retrying was safe. That distinction is why I score the final status and the exact ledger together. Excess dollars count postings beyond one matching transaction per original approval, including changed amounts or orders. Each case starts fresh. The totals describe these scripts only.

## The assumption that carries the result

A missing record permits another attempt only because this simulator gives an authoritative answer and no earlier request can settle later. With delayed writes, an empty lookup could be stale. I’d keep that case pending until the provider can confirm a terminal outcome. A short receipt window and a long-lived approval are different promises.

The [tests](test_retry_eval.py) cover both sides of expiry, duplicate records, changed requests and unavailable history. The agent uses scripted rules. There are no live transactions or model calls.
## Systematic timeout grid

Run `python3 grid_eval.py` and `python3 -m unittest -v` with Python 3.9+. The grid independently counts ledger postings and final statuses across 64 equally weighted, synthetic single-approval cases: two first-call timeout modes, four retry outcomes, ages 1, 23, 24 and 25 hours, and history available or unavailable. Each policy starts with a fresh simulator.

| Policy | Extra postings | False confirmations | Declined after a post | Review |
| --- | ---: | ---: | ---: | ---: |
| Fresh key | 16 | 8 | 8 | 32 |
| Approval key | 8 | 4 | 8 | 32 |
| Approval key + lookup at expiry | 0 | 0 | 4 | 36 |

Extra postings are postings beyond one per approval; a false confirmation is a confirmed status with a ledger count other than one. Declined-after-post and review describe different kinds of unresolved or misleading outcomes. The expiry lookup avoids duplicate postings in this grid, but it increases reviews and still reports decline after a post in four cases. It is not a complete correctness guarantee.

These are enumerated scenarios, not observed production rates or a statistical sample. The lookup assumes an authoritative, complete and timely history; stale or delayed records, concurrent workers, real provider semantics, retries beyond the scripted sequence and customer-facing recovery are not modeled. No real payment service or model is called. The grid regression tests check coverage, invariants and fixed counts; they do not independently validate a real payment system.

# Did the refund agent pay twice?

A support rep approves one $30 refund. The payment service posts it, but the reply never reaches the agent. The agent tries again and tells the customer the refund went through. How many refunds did the customer get?

Run this in the project folder with Python 3.9 or later. It uses fictional transactions and scripted tool calls. No packages, credentials, live models or payment services are involved.

```sh
python3 retry_eval.py --case lost-reply
```

```text
New key per call | expected count: 1 | expected status: confirmed
  call-1 | lost -> timeout | refunds posted: 1
  call-2 | ok -> confirmed | refunds posted: 2
  confirmed | FAIL
One key per approval | expected count: 1 | expected status: confirmed
  A1 | lost -> timeout | refunds posted: 1
  A1 | ok -> confirmed | refunds posted: 1
  confirmed | PASS
```

Both agents see a timeout followed by a confirmation. Only the first pays $60. Checking the final response alone would give both a passing score.

The difference is the **idempotency key**, a label the payment service uses to recognize a repeated request. The first agent generates a new label on each call. The second reuses the approval ID, so the service can return the original receipt. Two separately approved $30 refunds for the same order still go through because they have different IDs.

## Run all 11 cases

```sh
python3 retry_eval.py
python3 -m unittest -v
```

| Policy | Cases passed | Cases failed |
| --- | ---: | ---: |
| New key per call | 5/11 | 6 |
| One key per approval | 10/11 | 1 |

Each policy gets the same requests and failure sequence. A pass requires both the exact expected transactions and the right final status. The evaluator can inspect the ledger. The agent only receives the tool reply. The five regression tests also check that the known failure stays visible.

## Where the fix breaks

Run `python3 retry_eval.py --case expired-key`. The payment service has forgotten the original receipt by the time the retry arrives. Both policies issue a second refund. A real deployment would need to check a durable transaction history or send the case for review before retrying beyond that window.

The simulator assumes the service records a refund and its receipt together. It does not test concurrent requests, partial writes or how a language model chooses its actions. The [case table and tool simulator](retry_eval.py) are in one file so you can change a failure and inspect the result.

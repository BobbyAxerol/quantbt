# P3 Cost Zero-Account Fixture Successor

22 November 2026 UTC. The first preflight failed before any financial intent:
the harness constructed a codec probe with RangeIndex, while BacktestResultV2
requires DatetimeIndex. Source negatives/architecture passed; zero accounts,
zero timing samples. This is a harness fixture defect, not account failure.
Keep the original entry, worker, protocol and FAIL unchanged.

Under the existing completion contract, create `worker_s1.py` using a shared
explicit UTC index for the four probe pandas fields; no production/fixture/
economics/timed-call change. Add a source check for that exact correction.
Seal a successor entry and new protocol names; reuse the staged exact wheel
only after hash verification. Retry no account: all112prospective calls remain
unused. The existing 2,400seconds/deadline/caps include this failed preflight
and successor. No build/network/new profile or scope change.

# RI Phase 4 — Full withdrawal and terminal scope

The canonical unitizer distinguishes full external redemption, invalid
overdrawn capital, and nonpositive NAV from investment loss. Financial
WFO previously promoted a zero post-withdrawal mark to bankruptcy,
including when the withdrawn capital equaled the entire account NAV.

The scorer now labels exact full withdrawal `CENSORED` with
`FULL_REDEMPTION_SCOPE_END_REQUIRED`. It labels an overdrawn capital
transfer `INVALID` with `INVALID_REDEMPTION_CAPITAL`. Both retain the
measured pre-withdrawal return and raw account observations. Later
samples are censored and the scorer withholds full-horizon metrics.
An attached fee that creates an actual deficit at the withdrawal event
preserves the bankruptcy clock. Investment losses continue to use the
existing bankruptcy disposition.

Four cases reproduced the wrong status. The existing fee-deficit
outcome passed before and after the correction. The broader 352-case
source suite covers the scorer, policy and meta consumers, APF and
Quick. It retains the separate Quick physical drawdown warning. The
first cleanup verifier counted repeated text in pytest's display. The
corrected verifier checks four JUnit failure nodes and preserves the
first failure. Cleanup verifies 26 hashes, observes 294,912 more free
bytes and leaves no scratch.

Q121 /122 supplies the original observation contract and RI owns the
reader correction. Phase 12 qualifies both installed roles. Wider
financial execution and original evidence retain their own gates.
[Machine receipt](ri-full-closure-p04-redemption-scope-122.json)

# RI Phase 5 — Opportunity completion at the terminal event

The registered opportunity reader previously counted all primary
fills observed by expiry when deciding whether a `COMPLETE` fact
was valid. A terminal event with economic time 14 could claim
completion using a required leg first filled at economic time 15.
Both receipt orders reproduced the same conflict once the reader
could see both facts.

A declared completion now requires the registered leg quantities
by its own economic clock and still satisfies the existing
by-deadline check. A fill at the same clock can support completion
once its receipt is available under the existing cutoff.
The separately recorded protective unwind at 37 stays visible
after the opportunity deadline and retains its quantity. The
reader does not own the producer's actual positions or cash.
The API, schema, receipt eligibility and deadline columns remain stable.

The preimage has two expected failures and 14 passes. The
corrected opportunity, Quick dossier and publication roster passes
all 36 source cases. A native import guard is active. There are
zero financial runs, original payload reads or holdout looks.
The two scoped cleanup receipts record 1,671,168 tmpfs bytes
recovered and zero active scratch. Q121 /116 was sealed during
this lane. Its installed consumer requalification is separate.

`V12-36` gains local clock evidence. Original native observer,
grid and slot witnesses and `ALC-05` remain open with the producer,
portfolio and strategy owners.
[Machine receipt](ri-opportunity-completion-clock-115.json)

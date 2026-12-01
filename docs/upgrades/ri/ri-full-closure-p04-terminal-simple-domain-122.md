# RI Phase 4 — Terminal return numeric domain

Financial WFO observed a finite deficit of 50 after a positive
unit NAV of `1e-308`. The terminal simple return became `-inf`
at both a daily close and an intraday insolvency. The shared
unitizer could also emit `+inf` for both returns when a full
redemption followed an unrepresentably large gross return.

The shared unitizer now makes an unrepresentable terminal simple
return unavailable with `UNITIZATION_NUMERIC_OVERFLOW`. The WFO
scorer retains the physical deficit, unit NAV, original bankruptcy
clock and valid earlier return. Later samples remain censored.
An unrepresentable positive quotient still has a finite log return
through the log difference of its two observed NAVs. A nonpositive
unit NAV retains the existing log invalidity reason. The same inputs
with a representable simple return keep their prior results.

The three controls failed against the previous source and passed in
the corrected 347-case source suite. The suite covers the financial
scorer, WFO policy and meta consumers, canonical APF and public Quick.
The earlier Quick deficit case still emits one warning in the separate
physical drawdown calculation. Cleanup verified 25 hashes, observed
294,912 more free bytes and left zero scratch.

The sealed producer remains Q121 /122. Its installed artifact is the
baseline for the next Phase 12 check. RI owns this source correction
and reporting regression. Q121 owns the original financial facts and
the eligibility of wider account profiles. The slice uses synthetic
observations and performs no new execution or holdout access.
[Machine receipt](ri-full-closure-p04-terminal-simple-domain-122.json)

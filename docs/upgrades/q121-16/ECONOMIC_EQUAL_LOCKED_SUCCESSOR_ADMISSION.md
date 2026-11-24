# E121-06 Equal-Quantity Setup Successor

24 November 2026 UTC, prospectively under the standing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). Independent final
mapping review preserved at
`.maturin/q121-16-8/attempt-002/economic-waterfall-supplement-01/decision_review.json`
finds the original wording requires equal spendable/locked quantities. Prior
fixtures3/10 and8/2 qualify their financial branches, not that exact setup.
Keep both and every other completed control; no financial retry or engine bug.

Add exactly one separate Rust test/owner: QUOTE200, BASE available8/locked8/
principal100/interest2, fixed BASE FX1, opening NAV114. Partial interest-first
budget20 can spend only8, paying interest2 then principal6; terminal available0/
locked8/principal94/interest0, NAV114. Verify the equal opening quantities,
exact ordered four postings, unchanged locked amount, residual debt, dedup,
clocks and no extra expense. Capture actual state/valuation before assertions.

Use a new local-only external manifest/source/binary, reusing the inactive
isolated Cargo target only. Preserve all earlier source/request/binary hashes;
no old control rerun. Aggregate14test functions/15top-level owners is source-
derived, not measured generic native work. No wheel/SDK/production changes.

No cap or deadline increases: native900s combined with all earlier batch costs,
build300s/control30s, source300s combined, one worker/thread, RSS2GiB,
scratch512MiB, retained16MiB, full stdout64KiB, disk5GiB plus1GiB forecast,
available RAM512MiB and hard stop03:12:57UTC. The existing unused main source
reservation covers this finite preparation. Stop on unexpected failure without
retry. No optimizer, fit, install, download, benchmark, CI or release.

Correct the separate reward explanation to B cash55/claim0/account NAV55,
A account NAV50 unchanged, aggregate NAV105. This is a reporting correction
against retained output, not new financial execution. Preserve prior drafts
and both reviews; final adoption requires source/cold/architecture/docs and
host cleanup, not erasing the review's CHANGES_REQUESTED status.

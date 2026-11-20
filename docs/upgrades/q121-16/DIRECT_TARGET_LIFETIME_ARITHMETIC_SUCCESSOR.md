# Direct Target Lifetime Arithmetic And Owner Successor

20 November 2026 UTC. Original native lane stopped after five completed accounts:
units A/B, notionals A/B, weights A. All available native/public/source/work
outputs and the failing assertion remain unchanged. No engine defect was found.

The independent oracle and admission contained an arithmetic error. With lot
step 0.5, weight 0.2 gives floor((0.2*1000/128)/0.5)*0.5 = 1.5 contracts, not 1.
Capped fraction 0.8*0.25 has the same result. Their long-A entry/exit fees are
1.5 each and terminal equity 997; short-B remains -0.5, fees 0.5 each and equity
999. Units/notional/DCA long-A remains one contract, fees 1 each/equity 998.
Correct only these independently derived goldens; every input, constraint,
fee, risk predicate and production source stays unchanged. Add exact rational
arithmetic tests, not calibration to the observed result.

Cold-audit all five saved accounts with inert full-output codecs and reconstruct
their actual source/work ledger without execution. Keep the original FAIL.
Units and notional lifetime pairs remain reusable and must not run again.
Weights A is financially complete but its two-call owner lifetime is incomplete
because the process exited; do not claim the owner can resume.

Under the continuing completion authority, prospectively admit one new weights
lifetime A/B, plus the six unstarted fraction/transition/DCA accounts: eight new
accounts, thirteen cumulative. Their synthetic clock is shifted two days to
make successor request identities explicit; constant prices, economic settings,
entry/exit offsets and full outputs are unchanged. This is a new owner-lifetime
control, not replay of the five accounts to repair accounting or telemetry.
Separate paths and run/source IDs retain both generations. First successor
account must pass the corrected independent oracle and original producer
checks before the remaining seven. No additional account or automatic retry.

Keep the same exact wheel; reverify all retained staged members and source pins
before a successor zero-account handshake. No rebuild/reinstall is needed while
the original isolated target is retained and inactive. Requalification of the
affected source/cold harness precedes execution. All previous costs count in
the original 1,800/600-second ceilings, 11:30 UTC stop and unchanged resource/
output caps. This is a prospective thirteen-account amendment, not a reset or
retroactive promotion of the failed lane. Final custody/cleanup remain mandatory.

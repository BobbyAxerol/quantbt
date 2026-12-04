# Modeled amendment acknowledgements /132

Rust V6 modeled orders support `amend_accepted` and `amend_rejected`
in `OrderBusinessResponsePlan`. Each response names the command, order
and requested revision. The paired native artifact advertises
`order_business_amend_responses_v1`. A resumable stream seals the
authored response in its root. The plan row retains the authored outcome.
The native order report records the actual acceptance or rejection.

## Reproduced and fixed

The exact /131 pair rejected both amendment response values. Under
its default zero amendment latency, the fixture repriced the order at
submission time 12. The existing order skipped the old-price lot at 14,
the client received the amendment at 15, and one lot remained working.
A profile with an acknowledgement at 16 requires the old order to
stay executable through 14.

The native lifecycle keeps the old revision, leaves and reserve while
the amendment is pending. It checks the proposed revision against the
then-current fills, terms, risk and reserve at effect. A declared refusal,
a requested total below cumulative fills, a completed original order
and an early local price-band refusal preserve existing accounting. An
early local refusal yields its own client report. A later authored
response cannot reopen it. A valid reduction to the already-filled total
releases the remaining reserve at effect.

Under isolated and pooled cross margin, the repricing control fills
one lot at 50 and one lot at 49 on revision 1. It activates revision 2
at 16, skips 51 and fills at 53 at 18. The strategy receives this fill at
21 and the separate amendment report at 22. The final alpha book has
one lot, realized PnL of −148 and foreign cash of 26, including funding
and per-fill fees. Beta retains its short and both cash balances.
Same-timestamp quotes on either side of the declared amendment
microstep exercise the same rule without inferring intrabar order.

## Local qualification

- 148 source cases and
  472 installed-wheel cases passed. These cover the
  finite endpoint, stream, existing order business, TP/limit, risk, fee,
  funding, carry and correction controls.
- Three fresh-process restores cover pending acceptance, a potential
  below-filled rejection and a booked revision-2 fill before its client
  report. The /131 recovered-maintenance packet restored with zero
  repeated fills. The prior native wheel refuses the new amendment capability.
- The installed roster includes 20 cases for /94 FOK and
  /95 depth rule changes. Two valid historical depth packets restore and
  three stale or invalid historical packets are refused.
- The direct and sdist-rebuilt core wheels matched byte for byte. A
  fresh offline install verified RECORD and both imports. The rebuilt
  artifact used the identical direct-wheel regression receipt.
- The changed Rust engine passed 1,095 fresh engine
  tests with 12 explicitly ignored.
  Architecture and documentation link checks passed. Cleanup reclaimed
  304,328,704 filesystem bytes and retained the artifact evidence.

## Remaining scope

General action outcome, durable restore, native margin, arbitrary partial
liquidity, async execution and settlement, multi-currency and independent
hedge qualification, and phases 16.7 and 16.8 remain open. Receipt-aware
V6 action completion currently requires the recorded-report execution source.
V2/V3 retain the
historical reproduction contract. The historical Rust case still lacks
boundary evidence. Nautilus remains opt-in for owned stops. OHLC and OLHC
declare modeled price paths. CI and release await approval.

[Machine-readable result](modeled_amend_business_ack_result.json).

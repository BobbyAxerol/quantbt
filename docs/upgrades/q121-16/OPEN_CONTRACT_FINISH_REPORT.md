# Numeric Context Ownership And Instrument Domain Qualification

24 November 2026 UTC. Under [16.7/16.8](../../../upgrade/implement.md#q121-16-8)
and the [continuing completion contract](COMPLETION_EXECUTION_CONTRACT.md).
No CI dispatch, push, release or default promotion. 16.6 stays scoped complete;
R05 stays numerical INCONCLUSIVE. These controls are synthetic correctness
witnesses, not real-market profitability or venue-calibration evidence.

## Actual Software And Business Results

| Control | Measured outcome and scope |
|---|---|
| Numeric callback ownership | Reproduced a real public `ndarray.base` escape from a read-only visible row to unseen market rows. Fixed only `StrategyContextView`: lazy immutable row-only snapshots, context-local cache and lease checks. Seven source tests and seven installed derived-wheel executions pass. |
| Actual public numeric execution | One Rust session, three close callbacks; no bar-open API invented. First close command fills at next open 110, qty1, fee0. Equity 10,000 -> 10,010 -> 10,020; positions0/1/1. All five market fields expose immutable eight-byte row owners, not the full tape. |
| E121-01 metadata transition | Tick multiple1->5, minimum lots2->5, alias rename; quantity quantum remains0.01. Historical fill keeps definition1; new fill uses2. One physical holding0.03->0.08, cash992.00 plus marked holding8.00 gives NAV1,000. Old pending order cancels; invalid tick/minimum commands reject. Arbitrary quantity-quantum migration/rebasing is not certified. |
| E121-02 signed/zero/missing | Signed linear price-2->1 realizes+3; premium option loses6 and settles at zero payoff; negative funding credits1. Final NAV998 from1,000. Missing scenario mark is invalid/NaN, while actual zero mark is valid with scenario NAV996; risk base NAV997. |
| Inverse zero underlying | Nonfinal zero fixing rejects correctly, with complete INCOMPLETE partial output. Opening position1/basis100 and coin balance1 remain unchanged, zero postings. It is not a final-window mismatch: profile-window equality applies only to final fixings. |
| CAU-10 chronological labels | Reused saved actual interval/publication/eligibility outputs:10 intervals, six snapshots,26 included-row occurrences. Independent nanosecond checks exclude immature cutoff-crossing and end-plus-lag labels. No optimizer, model fit or account repeated. Arbitrary historical protected-window purge remains unclaimed; its previous strict XFAIL is not PASS. |
| CAU-09 supporting calendar | One actual calendar-dispatch pure test passes and the late-ready binding fixture is explicitly SKIPPED. The current WFO contracts still lack the complete typed handoff-ready/incumbent eligibility binding; CAU-09 stays OPEN. |

Independent standard-library reconciliation checks every posting and all seven
balance buckets, fill/definition/report clocks, actual public numeric state and
every visible-row owner buffer. Separate read-only review approves only the
three original selected clauses E121-01/E121-02/CAU-10.

## Source And Artifact Currentness

Core1.2.1 wheel SHA-256:
`6a4c1446d09d46ac301e77e2fdd1b51d07629bf787131dee2faddb5c119936a1`.
Sdist SHA-256:
`a4dea33c1425e5a107d0ab4d204167316cebccd4982147c4bfecfec8baf466e4`.
The sdist-derived wheel has identical whole member bytes. Compared with the
preceding core6e39, only `strategies/context.py` changes among639 Python members;
638 are identical. Native0.4.4 d8 is unchanged, with no Rust build this lane.
One numeric account qualifies the wheel; the second target reuses it through
whole-member/native identity plus its own origin and seven zero-account tests.
It is not counted as another financial execution.

No fill, account, fee, funding, margin, model, sampler or objective formula is
changed. Numeric market ownership/copy behavior changes intentionally; no
global unchanged-latency or performance-PASS claim is made.

## Work And Retained Failures

Four actual accounts: one metadata transition, one signed/domain composition,
one expected inverse rejection, one numeric callback account. The first three
are direct native financial dispatches; the fourth constructs one actual
FullReactiveSessionCore. Process-local owner IDs are not claimed globally
unique. There are zero optimizer proposals/model fits/native builds/network.

Fourteen distinct pytest PASS nodes have21 PASS executions including source
and installed reuse; one additional late-ready node is SKIPPED, not PASS.
Synthetic capture-boundary checks are separate, not extra financial controls.
The one core producer uses three hooks: wheel, sdist, sdist-derived wheel.

The metadata native account completed before a mappingproxy capture failure.
Its original full native packet was retained; cold recovery ran the actual SDK
report adapter over hash-pinned recorded buffers, not a live owner or rerun.
Original wrapper FAIL stays FAIL. The cold adapter's first missing-argument
failure is also retained. Numeric input tuple/list wire, opaque prepared-owner
capture and output-path attempts all stopped before native account creation;
their FAILs/debits remain. An initial synthetic capture preflight failed on
its registry path and is retained. No completed account was replayed to repair
instrumentation or obtain a newer receipt.

## Disposition And Next Work

The [successor register](effective_requirement_register_open_contract.json)
has144 selected literal profiles /3 accepted limits /163 OPEN dispositions.
All310 IDs,734 original fields,96 work packages and five original manifests
remain. OPEN records are not automatically bugs or new financial runs.
CAU-02 stays OPEN for a complete bar-open-capable profile; the existing public
profile above is close-callback only. CAU-09 typed activation and CAU-13 causal
producer provenance remain distinct technical work. Whole16.7/16.8 and final
five-manifest/docs/privacy/migration/handoff reconciliation are not complete.

The [result index](open_contract_finish_result.json) identifies complete raw
outputs, source preimages, installed origins, assertions, work and failures.
The protected two-read/host cleanup terminal is separately required there;
this report alone does not certify cleanup, whole-guide acceptance or CI readiness.

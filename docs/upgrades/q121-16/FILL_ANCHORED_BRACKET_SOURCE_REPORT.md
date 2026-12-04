# Actual-Fill Bracket Source Qualification

21 November 2026; baseline `e8d061c`. Status: SOURCE_QUALIFIED_PENDING_CUSTODY,
not native artifact/runtime qualification.

This increment composes shared exact relative levels and quantities with the
existing algorithm lifecycle, transport and cold reporting. It does not add
another engine/account or change legacy defaults. See the
[contract](../../contracts/fill_anchored_bracket.md) and
[admission](FILL_ANCHORED_BRACKET_SOURCE_ADMISSION.md).

## Implemented

- Immutable Python policy/target records and exact nested transport validation.
- Explicit first/full/terminal-with-fill activation and first-fill/VWAP anchor.
- Native exact entry-detail accumulation, report dedup, complete-prefix
  activation, frozen prices and cumulative actual-entry target ceilings.
- Shared OCO/expiry/rearm/commitment owner; no parallel reservation ledger.
- Conditional capability guard in both direct and envelope ingress; unchanged
  legacy requirements. New output sidecar joined to the public report by policy
  ID, with exact integers and support flags, not inferred closure.

## Evidence And Limits

724 distinct source tests PASS (no skips/failures), plus touched Rust formatting
and whole Python architecture PASS. The source suite covers unchanged legacy
constructors, shared independent numeric oracles, new typed records/transport/
capability guards, detach/immutability and exact policy-ID report joins.
35 new Rust witnesses are authored but NOT_RUN: 27 basis/resolver cases, six
algorithm-commitment composition cases and two exact output/ownership cases.
No parser-only synthetic test is presented as a real native transport proof.
No current native artifact, actual partial-parent account, accounting parity,
installed consumer or performance claim is granted by source tests. Existing
six closed-action public controls remain historical evidence under their exact
previous native source. Full P0-P3,16.7 and16.8 closure remains open.

No optimizer, financial replay, native compile/build, network, CI or release is
authorized in this source lane. All failures/costs and exact old evidence remain.
Exit requires two inherited hash passes, host-owner checks and exact inactive
scratch cleanup; the final result index and custody receipt will identify them.

## Decision And Cost

The new policy is useful for expressing relative multi-TP protection after
partial actual entry without a Python callback or requested-price VWAP. It does
not claim that a triggered exit has filled, that venue attached orders follow
the generic activation rule, or that flat inventory closes asynchronous money
obligations. Price resolution and cumulative quota facts are separately visible.

The three initial source gates consumed 15.605957 measured command seconds;
publication costs are additional and retained in the result index. No optimizer,
account or completed research evidence was rerun. Two worker write sets were
disjoint and both closed before source qualification. A later native admission
must qualify old protection behavior as well as the new partial-parent path.

Final machine-readable [result](fill_anchored_bracket_source_result.json) and
[cleanup](../../maintenance/Q121_16_7_FILL_ANCHORED_BRACKET_SOURCE_CLEANUP.md)
are created only by the cold publisher after its guards succeed.

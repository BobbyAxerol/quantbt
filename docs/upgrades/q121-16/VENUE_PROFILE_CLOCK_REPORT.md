# Venue Profile Clock Source Qualification

19 November 2026 UTC. **Source/pure qualified; financial and full P2/P3
qualification remain open.** This corrects the modeled-lowering boundary in
the earlier [443-case source snapshot](VENUE_PROFILE_SOURCE_REPORT.md), not its
historical receipts. [Admission](VENUE_PROFILE_CLOCK_ADMISSION.md) and
[machine-readable result](venue_profile_clock_result.json) retain the evidence.

## Confirmed Defect And Correction

The actual old helper accepted a decision at00:30 with command label01:00,
although the declared execution opening was00:00. It also rejected GTD expiry
at01:00 when arrival was00:00 and the expiry remained valid. Both are retained
zero-account counterexamples, not claims from a hypothetical matching engine.

Modeled lowering now requires exact `execution_index` and unchanged endpoint
configuration. It resolves the selected label to the same policy's actual open,
rejects decisions later than that open, refuses snapshot row0/unknown labels/
invalid calendars, and checks GTD against actual opening and explicit expiry
boundaries. Canonical command timestamps and financial engine clocks are not
shifted. Metadata `venue_modeled_execution_binding_v2` records the calendar,
row, label, actual open and policy identity; full-input hashes are not past
decision fingerprints.

## Evidence And Limits

| Evidence | Result And Meaning |
| --- | --- |
| Current complete collection |492 distinct pure cases PASS; includes49 new clock cases. Earlier443 are not added again. |
| Late decisions |Both venue contexts reject00:30,+1ms and+1ns after actual open. |
| Boundary decisions |Decision exactly at open is admitted; command retains its close label. |
| Calendar validation |Missing/naive/duplicate/unordered/NaT/misaligned/overlapping calendar rejected; microsecond storage preserves nanosecond meaning. |
| GTD |Closing-boundary expiry admitted when valid at open; expired/off-grid expiry and insufficient Binance arrival lead rejected. |
| Future calendar mutation |Full input identity changes, while the earlier resolved opening and venue mapping remain unchanged; not a financial mutation proof. |
| Execution in this lane |Zero native imports, financial entries, accounts, optimizer calls or builds. |
| Existing quantity guard |Unstable legacy preflight lot counts still reject; global rounding is not changed. |

Architecture, exact used-source versions, host-visible inactive scratch cleanup
and two protected hash passes are required in the linked result before local
commit. Both lanes' command time/retention count against the original budget;
the original19:57:20UTC hard stop is not reset. No Pylance signal was sent:
PID2814313 had already exited when checked.

## Remaining Acceptance

Actual native financial controls, partial/attached lifecycle, recorded-algorithm
composition, full P0/P3 route coverage, performance and final installed artifacts
remain separate requirements. Translation and pure tests do not certify venue
matching, queue priority, latency or historical rule fidelity. No default
promotion, CI, push or release occurred.

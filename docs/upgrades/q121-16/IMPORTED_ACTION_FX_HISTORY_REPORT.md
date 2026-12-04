# Imported action FX and the final cash receipt

28 November 2026 UTC. [Admission](IMPORTED_ACTION_FX_HISTORY_ADMISSION.md).

The original native replay starts with a four-lot long at basis 100. A
separate audited fill-replay owner proves the actual entry, opening cash
and currency units. The working reduce-only order originally sells one
lot at 95. Its exchange correction revises that fill to two lots at 96.
The original three-lot funding entitlement remains in force. Funding
posts −3, then a rate revision posts another −3 in settlement currency.
The remainder sells one lot at 98. The last lot expires at 105 and the
five-count settlement claim is paid at 19.

At 23 the native ledger actually converts 87 settlement counts at 3 and
pays a one-count reporting fee. Final reporting cash is 1,260, including
opening value 1,200. Revised trading fees total two settlement counts.
The observed FX basis yields reporting fee 5 and reporting funding cost
14. The standalone imported result correctly lacks whole-lifetime action
authority. The prior implementation also refused the history join after
receiving the exact prior FX evidence. Its history-only step applied the
foreign-opening guard before allowing the current FX attachment.

The history join now validates every supplied prior FX source against its
exact native segment when the prior FX prefix is complete. The current
book still needs its own actual FX source. Same-owner positions, units and
cash buckets must continue across the exact adjacent frontier.

| Observation horizon | Native accounting and actor knowledge | Closed-action result |
| --- | --- | --- |
| 28 | Reporting cash 1,260, foreign cash zero. The actual receipt of the conversion remains pending. | Open. Zero closed actions and undefined win rate. |
| 29 | The same cash is present. The actual client dispatch receives the conversion. | One closed action. Net +60, win rate 100%, allocated fees 5 and funding cost 14. |

The no-conversion original retains 87 foreign counts. Without the funding
revision the original converts 90 and finishes with reporting cash 1,269.
The cold readback preserves record-level funding, claim and actual receipt
facts. The durable control restores the exact 1 MiB caller state after
horizon 19. The suffix inherits two physical fills, books one new FX
fill and receives the previously queued claim at 21 and conversion at 29.

This qualifies a recorded working linear reduction with complete physical
owner history and exact causal FX sources. General multiple strategy and
package ownership, arbitrary carry migration, configured margin and
externally acknowledged execution remain OPEN. CI and release remain held.

## Local qualification and custody

Source, the installed wheel and the wheel rebuilt from sdist each pass
3,319 strict regressions and the maintained native imported-action test.
Cold readback reconciles 29 original native books without new financial
work. The three fresh restored suffixes collectively inherit six fills
and book three new conversion fills. Each uses the same exact native
provider from the preceding qualification.

Exact cleanup removed 37,300,792 logical bytes of scratch
and 16,931,186 logical bytes from inactive previous core
extractions. Original wheels, admitted books and the current installed
consumers remain available. The inherited custody gaps retain OPEN status.

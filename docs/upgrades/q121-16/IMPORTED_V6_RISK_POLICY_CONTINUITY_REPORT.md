# Imported V6 recorded risk policy continuity

The prior wheel let a detached native V6 owner apply different maintenance
and initial margin rates under the same profile ID, revision and effective
and availability times. The long and short positions, native cash, FX and
mark prices were identical. Both modes executed zero new fills.

| Native result | Original policy | Changed policy on prior wheel |
| --- | ---: | ---: |
| Maintenance margin per physical account | 10 | 40 |
| Maintenance margin for pooled cross | 20 | 80 |

An imported successor now uses the recorded predecessor's order risk
policy. Preflight compares margin parameters, profile and pool ownership,
collateral schedules, due obligations and the presence and age caps for
FX and marks. The opening timestamp advances and elapsed risk horizons
collapse according to the existing native law. Order risk still projects
the committed mark and FX values. The financial valuation haircut and
locked-collateral rules have their own continuity check.

The original native report also failed if a recorded stream passed an
explicit liquidity horizon before publishing. Order admission already
rolled such horizons forward. The report now reads the configured native
policy and uses that same rule. Under both margin laws the test moves
horizons (1, 2, 10) to (3, 10) at time 3. After append and restore at time
4 it reports (4, 10). A seven-unit future outflow leaves native liquidity
of 100 at the current time and 93 at time 10.
The direct native event-driven endpoint also rolls (10, 20, 45) to (35, 45).
Both cases retain their two recorded fills, seven-unit future liability and
terminal cash [423, 0, 201, 0].

The public constructor, the direct native factory and the V6 analytical
join share the preflight. A changed append leaves the generation and
checkpoint bytes intact. A compatible old checkpoint restores the same
long and short lots, [100, 100, 100, 100] available cash and maintenance
margin of 10 per owner, with pooled maintenance of 20. Reopening a changed
checkpoint with its original input fails policy validation. Reopening it
with an unchanged input fails checkpoint root identity validation.

Preserve the sealed predecessor's policy across a detached V6 boundary.
Profile updates across owners require their own execution authority.

General outcome, durable restore, margin, partial liquidity, async, FX
and hedge remain open. The historical Rust missing boundary, opt-in
Nautilus owned stop and modeled OHLC/OLHC paths retain their recorded
scope. CI, release, push and default promotion were outside this run.

[Main plan](../../../upgrade/implement.md#q121-16-8) ·
[General completion requirements](GENERAL_COMPLETION_REQUIREMENTS.md)

The source and both installed roles each passed 68 affected native tests. The source passed 3319 strict tests. The current native wheel passed 1035 unit and 47 product passes, with twelve unit tests ignored. The final cleanup inspected 174 host processes and left zero bytes in lane scratch. Available disk increased by 24576 bytes.

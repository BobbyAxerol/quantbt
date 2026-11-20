# Financial Controller Public Account Admission

20 November 2026 UTC, baseline `049e52b`, under
[Q121-16.7](../../../upgrade/implement.md#q121-16-7),
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and the linked
[Q121-15 detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous turn is PROGRESS: optional capture/V3 source join,1606source nodes and
60cold checks qualified. These do not prove actual public static/feedback usage.

## Frozen Inputs And Work Roster

Use one tiny public synthetic request, not an old market campaign/optimizer.
Reuse certified request components, remove conversion/funding events and open
one account with1000modeled USD, no other inventory/credit/debt. Preserve the
controller's explicit USD/index-point instrument, quantity quantum0.001,
tick0.01, budget100, fee0.0004, gross IM10%/MM0.5%, finite price/capacity rules.
First open at1h+2ms: request1000lots, fill600 at100; completed range at2h+1ms
touches SL90/TP120, stop-first with capacity200; next open2h+2ms closes400 at100.
No backdating or invented intrabar path. All events/FX/risk clocks stay explicit.

| Case | Public route | Capture | Retention | Expected account |
|---|---|---|---|---|
| A01 | static orders | controller off | audit | Flat, NAV997.9528 |
| A02 | static orders | on | audit | Same economics; native ranges1/opens2 |
| A03 | feedback, empty commands | off | audit | Same economics |
| A04 | feedback, empty commands | on | audit | Same economics; original callbacks observed |
| A05 | static orders | on | compact | Same terminal state/counters; audit omitted explicitly |
| A06 | static orders | on | score | Same terminal state/counters; audit omitted explicitly |
| A07 | event-only static | on | audit | USD1000flat; observed absent controller, not zero phases |
| A08 | feedback expected callback stop | on | audit | Stop after received position400 at2h+1ms; NAV997.9688, residual400 retained |

Normal fees:0.024+0.0072+0.016=0.0472USD; realized PnL-2USD.
Expected failure-prefix fees0.0312USD/PnL-2USD; no final flatten/advance to2h+2ms.
One native account maximum per case, eight cumulative; no retry/replacement.
Use genuine source/task/window/request binding around the existing SDK endpoint;
no new account engine or injected fills. Capture differences are not changed
economics. These new feature/owner witnesses do not rerun any completed study.

## Ordered Gates And Custody

Source-only builders, strict ingress, independent Decimal/golden and complete
writer/error-alias negative tests first; architecture and unchanged production/
Rust source identity. Fresh-stage exact cd5274b8 wheel, verify RECORD/origin/
versions/capability/class and zero-account surface before finance. No rebuild.

Persist debit and complete native output before accounting/report assertions.
Use the existing inert full-getter archive, including the new frozen work
objects. Store complete public metadata/history/report and original source/
capture/controller/ledger views. Native caps stay256arrays/256KiBheader/4MiB,
financial JSON256KiB/public2MiB. This is a prospective measured-output admission
for this exact finite roster, not a static bound certificate. Retain complete
overflow/error and stop; never truncate fields or suppress audit.

For A08, preserve the exact registered exception/args/trace/attributes. Its
`quantbt_financial_partial` must be the same captured native root; use an
explicit versioned alias reference, not duplicate arrays or drop the attribute.
Unknown exception shapes remain FAIL/uncertified. Capture known failed work
before owner close; no financial replay to repair a wrapper/oracle failure.

Gate the next case on complete output/current case accounting/support. Final
cold readback, off/on and static/feedback full financial-field parity exclude
only the explicitly nonfinancial actual-work owner/generation identity; preserve
all raw originals. Check retention, event-only absence, expected failure prefix,
immutable observations, source joins and original callback/crossing counts.
No aggregate checkpoint delta, daily-NAV/scored-bar or whole-WFO certification.

## Resources And Cleanup

Lane `.maturin/q121-16-7/attempt-001/financial-controller-public-01`, hard stop
20November2026 15:00UTC. <=1200command seconds including180final custody;
source commands<=120seconds/native control<=120each, one worker/numeric thread,
source RSS512MiB/runtime2GiB, scratch128MiB, new retained96MiB plus16MiB
publication/Git. Worst-case eight finite output sets plus source/error/cold
logs fit this allowance; forecast disk256MiB in addition to5GiB reserve,
RAM available>=512MiB/inodes>=10000. No native build, optimizer/model fitting,
JIT, real data/network, timing comparison, CI/release or other service changes.

Parent custody is financial-controller-capture-source-01's final protected delta.
Archive source/doc preimages before changes. Seal after writers close. Host
PID/FD/maps checks and two protected hash passes precede deletion of only this
ignored inactive scratch; retain exact wheel, all original outputs/errors/FAILs,
source/Git/data/alphas/env/offline dependencies. Report genuine free bytes;
fresh native staging is required after cleanup.

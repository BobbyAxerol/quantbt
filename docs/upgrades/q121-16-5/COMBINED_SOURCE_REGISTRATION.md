# Q121-16.5 - Combined Builders, Cold Oracle And Output Proof

## Authority And Baseline

Owner approves implementation of the research builders, independent cold oracle,
full-output proof and pure/architecture gates after `55c1fe8`. The source cap is
explicitly amended **600 -> 900 seconds cumulative**, carrying the previous
upper537.9801859859729seconds. This grant adds at most300seconds including
preflight, tests, architecture, custody and cleanup;120seconds per command.
Every old PASS/FAIL and debit remains. No automatic retry after a failed gate.

The [design admission](G_REQUEST_ORACLE_ADMISSION.md),
[sealed design register](g_request_designs.json),
[phase](../../../upgrade/implement.md#q121-16-5) and its detailed guide links
remain normative. Keep D04-D09 and the separately labeled D01N variant; exact
P04/P05/P06, full ATM-10/LEG-11 and base-fee/nested activation remain held.
Do not relax any account/risk/fee/clock predicate. No source data acquisition,
payload decode, native import/account, restore, wheel build or phase16.6.

## Implementation And Gates

1. Build fresh immutable typed public financial/envelope trees using existing
   dataclasses; no execution helpers, test-module imports or alternate engine.
   Bind complete request hash, design/source/artifact identities and effective
   prefix clocks. Reject unsupported IDs, mutated inputs and forged admission.
2. Extend the research cold oracle through the existing packet/read-only array
   contracts. Reconcile actual fills, postings, balances, reservations, position
   lots and ownership before scalar goldens. Physical, received and projected
   states must remain separate; no fabricated status injector or summary oracle.
3. Reuse Layout/CapturePlan/ClosedCapture and immutable publisher. Prove complete
   nonempty algorithm/package/history/risk output domains from actual source;
   unknown or oversized domains stay HOLD/REJECT, not guessed or truncated PASS.
4. Test constructors/capabilities/ownership, ID and clock boundaries, exact
   units/expected arithmetic, source invalidation, full getter/mask/alias/error
   custody and deliberately corrupted cold inputs. Synthetic objects certify
   only the oracle/writer, never native account conformance.
   Component goldens and whole-packet negative tests are distinct from a
   positive full-account packet audit. The latter is not claimed without a
   complete source-compatible packet. Initial order risk does not imply an
   explicitly unrequested terminal native risk report.
5. Seal before collect, collect before tests, tests before architecture; assert
   zero skips, denied execution/import/network/payload access and unchanged core/
   Rust. Failed command closes this lane until separately approved recovery.

The shared research capture successor projects only the exact public
`FinancialObservationHistory` class through the existing buffers/header schema.
Mask links below the same explicitly absent nullable object may be absent
together; present objects still require every value/mask pair. Arbitrary classes,
missing getters and one-sided masks remain rejected. Preserve the prior design
pin table; the context records its old/new capture hashes explicitly. Core,
Rust, getters, account arithmetic and output limits are unchanged.

## Resource And Cleanup Inventory

One test worker/one numeric thread; two sidecars may author disjoint source but
must not execute tests. RSS<=512MiB, scratch<=32MiB, new retained<=2MiB and
whole-phase nonraw<=96MiB. The existing guard conservatively reserves
>=5GiB+512MiB free disk,>=512MiB RAM available,
>=10000free inodes. Exact scratch is
`.maturin/q121-16-5/attempt-001/scratch/g-combined-source-01`; exact retained lane
is `.maturin/q121-16-5/attempt-001/g-combined-source-01`. Do not reuse the
almost-full6MiB sourceproof lane or change its cap.

Inventory before launch: only that new scratch directory and its pytest files
are deletable; no build cache, source, environment, private data, current wheel,
source archive, old packet or receipt is disposable. Verify host PID/cwd/FD/maps
and custody before deleting this ignored inactive scratch. Preserve every log,
JUnit, input/certificate manifest and failure. Fresh native staging is neither
created nor authorized. Native execution/count/admission still require a
separate approval after these source gates; no CI/push/release.

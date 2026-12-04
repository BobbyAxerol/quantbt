# RI Phase 1 — A01 portfolio fee alias and separate native WFO fees

Step 3 advances the archived A01 mapping with two distinct receipts.

- On exact OMA candidate `e1842fa`, the scoped ISS41 test compares
  the public portfolio endpoint's explicit one-way rate 0.0005
  with legacy `fee=0.001`. The 100-notional entry and exit each
  cost 0.05, and both reach terminal equity 9,999.9. The named
  XML records pass in source, direct and sdist-rebuilt roles.
  The test fixture bytes match Q121 /135. The test execution
  belongs to OMA's artifact tuple.
- On the retained Q121 synthetic public WFO tuple `17c53f1`,
  RI independently recalculated the 64 fees from 32 raw native
  accounts. Every fee equals 0.0004 × its actual fill notional,
  with exact binary equality and a consistent account fee total.
  All fills use one unit. The observed notionals run from
  108.524051 to 119.555799. Each pair preserves the next-open entry and
  exit clocks. These are the registered fixed scenarios of the
  historical public WFO study.

The original prepared route still needs the same 2,000-notional
fill, 4 bps, config alias and matching account evidence in one
authorized run. Q121 execution, WFO and the original custodian
own that join. RI owns the evidence mapping. A01 and final
`INT-02` remain open.

The first verifier retained its tagged-scalar parsing nonpass.
The corrected read rehashes 54 paths, with zero scratch, new
financial executions and independent looks.
[Machine receipt](ri-full-closure-p01-a01-fee-alias-witness-135.json) ·
[Phase 1 source bindings](ri-full-closure-p01-bindings-135.md) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p01-a01-fee-alias-witness-135)

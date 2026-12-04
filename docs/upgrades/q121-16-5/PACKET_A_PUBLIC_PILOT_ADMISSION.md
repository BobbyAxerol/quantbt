# Packet A Public Pilot Admission Design

**DESIGN_ONLY / NOT_READY / ZERO_NATIVE_ACCOUNTS_AUTHORIZED.**
This document does not activate native execution. Read the current
[source result](PACKET_A_PUBLIC_PREPARATION_REPORT.md) and
[compiled artifact result](PACKET_A_NATIVE_QUALIFICATION_REPORT.md) separately.
Existing16.5and guide08/10/11goals are unchanged; no new phase or endpoint.

## Fixed Route And Prospective Cases

Reuse the existing `QuantBTEndpoint.simulate(financial_request=envelope)`
orders route, backend `native_event`, native backend `rust`, accounting
`native_currency_v1`, no family/strategy callback. The source-sealed constructors
are [requests.py](../../../tools/q121_runtime/packet_public/requests.py).
One account, two currencies, spot, openingQ2000/A0, whole horizon100, zero fees,
unit price/quantity/currency quanta1. No borrowed money or fake fill injection.

| Case | Input/required boundary | Native proof still required |
|---|---|---|
|G01/P04 |Entry10at100, TP4working, stop6business-rejected5 |Post-native-report/pre-retry at5:Q1000,A10,reservedA4,freeA6,pendingStop10 |
|G02/P05 |Same allocation; stop accepted4withGTD5, parent/TPGTD100 |True expiry, not cancel/fill; native release and received wallet shown separately |
|G03/P06 |TP2at110,stop3at94; TPcancel rejected6, stopcancel effective8 |Report-applied frontier then distinct corrective dispatch at6:Q1502,A5,TP2executable,stop3pending,Incomplete/KNOWN_CANCEL_REJECTED |

Each case has a full future suffix variant changing only observations/liquidity
after its registered frontier. Compare every earlier actor/frontier field,
not only terminal equity. Each also has an explicit plan-disabled default
control and score/compact controls:15unique prospective current-wheel requests.
This roster is not an account grant. Nonempty ownership checks should reuse
those outputs, not add account runs just to mutate getter copies.

Plan-disabled controls are not counterfactual equivalents to opt-in rejection
or expiry. Cross-wheel default parity requires exact compatible old/new input
contracts and a separately enumerated baseline roster. The old wheel cannot
run explicit new child-expiry capability. Do not claim current defaults are
financially equivalent merely from equal config/version or source-only tests.

## Preparation Gates Before Any Execution Grant

1. **DONE, source scope only:** the approved child-loop variable recovery has
   110freshPASS/34verified reusedPASS,2128pins and architecture/host cleanupPASS.
   The original FAIL and costs remain; this does not clear the next two gates.
2. Qualify a complete matched positive cold packet, negative field/clock/mask/
   reserve/history tests and full financial/public explanation custody. No
   synthetic schema-only or terminal-wallet substitution for this chain.
3. Close actual-output cardinality/string/exception bounds under unchanged
   caps, or separately propose a measured-output contract specifically for
   these fixtures with full overflow preservation. The current13MiB header
   envelope is a HOLD, not an admitted output budget or actual output size.
4. Freeze final request/oracle/roster/source and exact wheel/extension hashes.
   Fresh stage outside the primary environment; RECORD/origin/API0.4/ABI0.5/
   all required capabilities and complete runtime getter roster before mutation.
   No native rebuild is currently required by these research-tool changes.
5. Only then present finite account/command/time/RSS/retained/scratch budgets
   based on this exact writer/graph and remaining phase capacity. Old600s source,
   1800s compiled or night grants do not authorize a financial call. Reserve
   complete outputs and fail-stop custody before launching, not after overflow.

## Required Runtime Evidence, Not Yet Obtained

Save intent and full result/partial output before assertions; no automatic
account retry. Bind command/revision, report/event/phase and journal operation,
distinguish source/exchange/received clocks, inspect all later retry obligations.
Verify actual lots/cash/reservations/fees/NAV and requested observations across
retention; no metric recomputation or account execution inside reporting.

Check fresh nonempty parent/frontier getter copies, nested mutation, immutable
buffers and owner lifetime/independent-run ownership. Pure signed128-bit codec
controls are not evidence that an account emitted a native value outside i64;
reuse the already-qualified Rust FFI witness only within its actual scope.
Keep request future schedule inaccessible to received-only strategy contexts.

Exit must report exact current public witnesses or retained named failures,
source/output limits, cost and host cleanup. Strict observed queue/sequence,
venue-native RFQ and empirical calibration remain blocked as previously agreed.
No automatic16.6/CI/release approval follows a source or pilot PASS.

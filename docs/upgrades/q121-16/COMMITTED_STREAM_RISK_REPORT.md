# Native financial stream risk uses committed FX

28 November 2026 UTC. [Admission](COMMITTED_STREAM_RISK_ADMISSION.md) and
[machine result](committed_stream_risk_result.json). The open requirement
register is maintained here. [General requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The previous stream could restore a pending maintenance order and execute
correctly with newer native FX while the diagnostic report used its frozen
input quote. The cross report showed collateral 296 and maintenance 300
after the matcher had already refused the order because the pool recovered.
The old stream also refused a caller-supplied price mutation in the final
diagnostic template.

The optional `financial_stream_committed_risk_report_v1` capability
binds report price authority to the original lifetime. It values the report
with committed marks and FX from the same native owner as the matcher,
subject to the declared report price validity rules. The input report
template remains immutable except for the horizon. A compatible
result exposes `actual_price_basis="committed_carry_prices_v2"`.

| Source restore control | Executed result and risk |
|---|---|
| Pooled cross, FX recovers to 1 | The delayed IOC is refused at arrival 11. Zero new fills. Collateral 153, maintenance 150 and deficit zero. |
| Isolated, same market and FX | One long lot closes at 60 and books −40 realized plus fee 1 in settlement currency. Three long lots remain, cash 176, collateral 56 and maintenance 90. |
| Isolated and cross, expired native FX | The pending IOC refuses at 11. Both retain the original two fills and positions. Collateral and maintenance deficit are unavailable. |

The exchange dispatches FX at 10, ahead of the scheduled arrival at 11
and its declared client receipt at 13. The native owner keeps separate
physical inventories and currencies. There is no implied currency
conversion in these books. Open positions keep the action outcome open.

Source, wheel and the wheel rebuilt from sdist execute both modes in the
same process with separate financial owners and identical input horizons.
The candidate restores 12 checkpoints with the complete 1 MiB caller
payload. Cold readback agrees across all software targets on 54 original
books, 75 physical fills, 32 inherited fill observations and 12 repeat
observations on the same live owners. The totals include the preserved
reference ledgers and 16 successfully restored reference and current
lifetime suffixes. The cold runner starts zero financial owners.

The first isolated comparison rejected the opening short under its own
margin policy. The paired successor redistributed the same total capital
so both modes could own the intended holdings from the outset. Earlier
streams refused explicit strategy decision times, and earlier recovery
appends refused a caller-side change to frozen risk prices. Their receipts
remain available. The source paired harness also preserved its stops
before the successor handled all received feedback and wrote a fresh path.
An initial strict regression stopped at the filesystem reserve threshold.
The next run reused the same binaries after exact compiler scratch cleanup.

This scope covers gross native risk on the existing static maintained
position route. Broader strategy callbacks, general margin and liquidity,
async authority, foreign settlement and imported outcome remain OPEN.

## Terminal custody and scratch cleanup

The terminal check removed 37,198,568 logical bytes in
3,502 inactive scratch files. It also retired
2 superseded core-only extractions,
covering 16,880,746 logical bytes in
1,520 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by 162,054,144 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 502,950 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `cross-isolated-fx-maintenance-49/exit-custody.json` links the receipt.

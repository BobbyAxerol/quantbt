# Q121-16.4 Long-Campaign Cleanup

Status: **PASS_EXACT_INACTIVE_SCRATCH_REMOVAL**, local operational gate only.
Read the [campaign result and limitations](../upgrades/q121-16-4/LONG_CAMPAIGN_REPORT.md).

The separate [conditional grant](../upgrades/q121-16-4/long_campaign_admission.json)
allows one worker/thread, RSS2GiB, scratch256MiB, entire-phase retained128MiB
(target96MiB), availableRAM512MiB and diskreserve5GiBplus512MiBforecast. Exact
inventory was declared before tests/preflight/finance; no budget reset or
unreviewed scratch root is added during cleanup.

Terminal finance/readback/render owners are reaped and receipts complete. Host
PID1is`systemd`;173hostPIDs are checked through command lines/cwd/FD/maps, with
0busy owners. Protected source, current dirty user changes, exact old/new wheels,
raw data, original/fresh financial packets, all failed/passing evidence and
environments:6,852files verified,0mismatch.

Only these reviewed ignored reproducible roots are removed:

- `.maturin/q121-16-4/attempt-001/scratch/observation-v2-import`
- `.maturin/q121-16-4/attempt-001/scratch/long-campaign-pytest`

| Measurement | Actual |
|---|---:|
| Available bytes before |14,045,065,216 |
| Available bytes after |14,051,991,552 |
| Observed free-byte recovery |6,926,336 |
| Free inodes after |6,212,011 |
| Entire-phase retained at check |57,298,944bytes |
| Cleanup elapsed |4.085608seconds |
| Environments removed / services stopped / newnative sessions |0 /0 /0 |

Both registered roots are absent. Native restoration is required before reuse;
cleaned staging is not an installed-consumer certificate. No broad cache purge,
environment removal, receipt rewriting, artifact deletion or service stop occurs.

Immutable receipt and protected manifest:
`.maturin/q121-16-4/attempt-001/long-campaign/commands/cleanup-01/`.
Operational PASS does not close the activity/family gaps of whole16.4or promote
observed execution, profitability, remote tests or release.

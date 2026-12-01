# RI Phase 12 — Installed full withdrawal scope on Q121 /122

Candidate `3ed4cf2c8495b8c853bcd4863b09c592b2a46039` composes Q121 `fd80034017df2cdc9c6a6cc721689429118810aa`
with RI `4f4d388dcc82ff0a90e4db7eee3ebb6e8fdff5c5`. The sole replaced package
member is the financial WFO scorer. The direct and sdist-derived wheels
match at SHA-256 `efa939e29d731038257aa18e49ee2a620763c3cc63da2dd7750b006e1a17105f`. Both have 829 package members
and 834 RECORD rows.

Source and both installed roles pass 236 readers. They preserve the
231 prior cases, add five withdrawal and fee controls, and retain 46
fixture digests plus one verified replacement. Exact full redemption
and overdrawn capital preserve the observed prefix and raw valuations
and keep full-horizon scoring unavailable. A same-event fee deficit
retains its bankruptcy clock. Each role retains one earlier physical
drawdown warning.

The first final verifier expected calibration stream hashes in the
previous summary. The corrected verifier compares logs from both
reader candidates against the original /122 stream hashes. It
retains the failed verifier and uses the same test artifacts.

The 14 native ingress pairings remain attached to `9f66fd4436ad88f8d69ab0e5c34d38b8d6b6ad5c`.
The native artifact is unchanged. Q121 retains the 42 expiry authority
failures. Cleanup verifies 129 retained hashes, observes
121,405,440 reclaimed tmpfs bytes and leaves zero scratch.
There were zero new financial executions, restores or holdout reads.
[Machine receipt](ri-full-closure-p12-installed-redemption-scope-122.json)

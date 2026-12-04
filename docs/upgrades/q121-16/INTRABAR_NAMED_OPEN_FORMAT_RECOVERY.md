# Named-Open Source Formatter Recovery

18 November 2026 UTC. The manual formatter command incorrectly selected
edition 2021. Existing let chains require the workspace's declared Rust 2024;
this was a harness error, not a Rust compiler or accounting failure. The
post-patch seal was then created despite that failed formatter command. No
post-patch account/test/build was launched. Preserve failed driver/seal bytes,
console diagnostic and a conservative one-second debit.

Correct only the formatter edition and select an explicit third registration
for the updated harness. Verify `rust/Cargo.toml` before sealing, format the
same two files mechanically, then run the strict 2024 format check, pure and
architecture gates. Existing pre-patch four-account results stay retained
under their own seal; do not rerun them. All financial predicates, expected
values, caps, source deadline and prior costs remain unchanged.

# Attribution Container Recovery

The cold API comparisons and all five monetary assertions completed. The
post-write harness then applied the16MiB private-response cap to an aggregate
container holding BOTH old and new private responses, public output, Markdown
and duplicated attribution. The original FAIL/output/cost remain, not a PASS.

Measured complete bytes: default8,133,028; attributed private8,596,668;
public177,242; aggregate17,487,203 (lossless gzip1,897,599). Each individual API
response fits its unchanged16MiB private/2MiB public cap. Cold recovery reads
the saved complete container, verifies per-response bytes and monetary/source
bindings without rerunning SDK/account. New installed container cap32MiB is
explicitly separate from API response caps, within retained64MiB; no fields,
audit or assertions removed. Original hard stop/source/whole budget unchanged.

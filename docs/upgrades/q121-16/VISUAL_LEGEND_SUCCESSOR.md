# Unit-Margin Repair - Legend Clearance Review

Independent read-only review accepts prior successful-request reuse on pinned
fixed inputs, but identifies a potential new branch: moving a long legend by
the full axis shift could overflow its previously fitting space. This was not
demonstrated on retained inputs. Address it before actual mobile continuation.

Clamp only the legend's optional rightward shift to available space before the
unchanged axis right boundary; if already wider, keep its prior anchor. The axis
repair/data/limits/tolerance stay unchanged. Add fake-artist source tests for
full clearance, one-pixel clearance, already-wide legend and no legend. No new
Figure is needed. Existing short-legend fixture remains on the identical full-
shift branch; its89 source nodes are source-verified reuse, not rerun.

Use fresh source-07 and the same proposed runtime-03, keeping00:55UTC source
stop/600 cumulative command seconds,40 cumulative source Figures, original
runtime deadline/1,800seconds/128Figures and all resource/output caps. Only the
two missing financial/mobile requests may render after pure/plan/architecture
and host cleanup PASS. Preserve original FAILs and all costs; no finance/build/
native/optimizer/network/CI/release. The reviewed issue is fixed, not waived.

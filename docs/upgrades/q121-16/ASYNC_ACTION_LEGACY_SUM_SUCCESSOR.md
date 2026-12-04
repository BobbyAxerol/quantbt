# Legacy Open-Valuation Order: Source Successor

22 November 2026 UTC, before final custody; same source lane and 04:42 hardstop.
Initial 264 source/report and 20 publication tests PASS and remain retained.

Final source review identified a compatibility gap introduced in this lane:
the new action helper groups unrealized values by action. For legacy-only
records in order A=1e16, B=-1e16, A=1, regrouping changes the recorded sum from
1 to 0. Legacy aggregation must preserve original record order exactly.

Before any final claim, preserve the current reducer/test images, add this
literal regression and keep the original direct sum for legacy-only action
populations. The new V2 whole-action valuation remains once-only. No account,
native or economics model changes. Run the affected source roster under a new
registration, retain the initial passing receipt without summing repeated nodes,
then current architecture and custody gates. All prior costs and caps remain;
no new financial/optimizer/build route or deadline reset is authorized.

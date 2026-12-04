# Reached portfolio beta-neutral defect

25November2026UTC, within the owner's general portfolio correctness review and
the same finite dca-cycle-portfolio-01 lane. Source review finds a concrete
allocation inconsistency: non-equity `_apply_mode(beta_neutral)` halves a
one-sided beta exposure instead of making it flat; the equity-sizing kernel's
existing mode5 explicitly returns zero when either beta pole is absent. Example
units(2,0),prices(100,100),betas(1,1) becomes(1,0), beta exposure100, which is
not neutral. A mode name must not certify neutrality for this output.

First retain a pure literal red witness. Repair the NumPy transform by the same
two-pole eligibility rule as the existing kernel. Version the allocation policy
as `beta_neutral_two_sided_v2` in metadata/capability documentation, keep actual
neutrality after quantity/margin constraints separately disclosed and test
two-sided outputs unchanged. This is an explicit numerical bug correction,
not a performance change, default backend promotion or a new account engine.

Add four literal source public portfolio controls on the real Numba owner:
positive-only, negative-only, mixed signed betas with one beta pole (all flat),
and balanced(2,-1),betas(1,2),prices[(100,100),(100,100),(110,90),(105,95)],
targets[(0,0),(2,-1),(2,-1),(0,0)]. Balanced expected accepted units atbar2
(20/11,-10/9), terminalNAV10000+30-100/11-50/9, fees0. All four-bar, one
sharedcapital10000,leverage10, explicit target_units, no funding/costs. One
positive-only beta control per installed target adds2calls. Whole financial
forecast36->42 under unchanged64cap; source24->28, installed7per target.
Real JIT uses the exact registered scratch/numba cache, one numeric worker,
120s/command/1200s cumulative,2GiBRSS. Disk/RAM/whole160MiBforecast unchanged.

No DCA account replay: its executed dependencies do not import/use the changed
portfolio transform. Previous portfolio beta outputs retain original scope;
current changed branches require these new accounts and exact installed joins.
Other portfolio methods remain inventory/design scope, not all-mode acceptance.

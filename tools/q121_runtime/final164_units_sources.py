"""Complete accepted short-pilot roster and retained-only reconstruction."""
from dataclasses import dataclass, replace
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from typing import Callable

from quantbt.contracts._shared import canonical_json
from quantbt.core import financial_replay as f
from .final164_units_registry import DimensionError


@dataclass(frozen=True)
class Profile:
    family: str
    profile: str
    scenario: str = "base"
    blocked: str | None = None

    @property
    def key(self):
        return ":".join((self.family, self.profile, self.scenario))

    @property
    def retention(self):
        return {"weekly_score": "score", "weekly_compact": "compact"}.get(self.profile, "audit")


PROFILES = tuple(Profile(family, "weekly") for family in ("funding", "basis", "financed_carry")) + tuple(
    Profile(family, "weekly_fee_00008", "adverse") for family in ("funding", "basis", "financed_carry")) + (
    Profile("funding", "weekly_half_capacity", "adverse"),
    Profile("funding", "weekly_exit_price_plus10", "adverse"),
    Profile("financed_carry", "weekly_capacity_reject", "adverse"),
    Profile("financed_carry", "forced", "base"), Profile("financed_carry", "forced", "adverse"),
) + tuple(Profile(family, profile, scenario) for family, profile in (
    ("index_basket", "bands_v2"), ("triangular", "bands_v2"),
    ("stat_arb_pair", "stage2"), ("cross_exchange", "stage2"),
    ("calendar_spread", "pre_expiry"), ("portfolio", "clock_v2")) for scenario in ("base", "adverse")) + tuple(
    Profile("funding", "weekly_" + level)
    for level in ("score", "compact"))
RUNNABLE_PROFILES = tuple(v for v in PROFILES if v.blocked is None)
ARM_SURFACES = (("baseline", "family"), ("rename", "family"), ("denomination_x100", "generic"))
NATIVE_SESSION_PLAN = tuple((row.key, arm, surface) for row in RUNNABLE_PROFILES for arm, surface in ARM_SURFACES)
PLANNED_NATIVE_SESSIONS = len(NATIVE_SESSION_PLAN)


@dataclass(frozen=True)
class Pilot:
    row: Profile
    request: f.FinancialReplayRequest
    spec: object
    new_strategy: Callable
    source_identity: str
    prefix: str


def reconstruct(row, root=None):
    """Retained archive/builders only; no download and no long-campaign rerun."""
    if row not in PROFILES:
        raise DimensionError("profile not indexed in the accepted roster")
    if row.blocked:
        raise DimensionError(row.blocked)
    root = Path(root or Path(__file__).resolve().parents[2])
    if row.profile.startswith("weekly") or row.profile == "forced":
        from .pilot164_inputs import prepare
        from .pilot164_policy import WeeklyPolicy, EXIT
        from .pilot164_request import make_request, family_spec
        facts = prepare(root)
        if row.profile == "weekly_exit_price_plus10":
            facts = replace(facts, perpetual=tuple((t, str(Decimal(a) + 10), str(Decimal(b) + 10))
                if t >= EXIT else (t, a, b) for t, a, b in facts.perpetual),
                source_identity=sha256((facts.source_identity + ":declared_exit_price_plus10").encode()).hexdigest())
        if row.profile == "forced":
            from .traded164_control import make_control, ForcedFinancingPolicy
            request = make_control(facts, "full" if row.scenario == "base" else "adverse")
            factory = lambda: ForcedFinancingPolicy(facts)
        else:
            request = make_request(facts, row.family, retention=row.retention,
                fee="0.0008" if row.profile == "weekly_fee_00008" else "0.0004",
                capacity_fraction=Decimal("0.5") if row.profile == "weekly_half_capacity" else Decimal(1))
            if row.profile == "weekly_capacity_reject":
                request = replace(request, carry_bundle=replace(request.carry_bundle, events=tuple(
                    replace(e, payload=e.payload[:4] + (500 * 100_000_000,) + e.payload[5:]) if e.kind == "borrow_terms" else e
                    for e in request.carry_bundle.events)))
            factory = lambda: WeeklyPolicy(facts, row.family)
        family = "spot_perp_cash_carry" if row.family == "financed_carry" else row.family
        strategy = factory()
        return Pilot(row, request, family_spec(request, family), factory, facts.source_identity, canonical_json(strategy.view))
    if row.profile == "bands_v2":
        from .spot164_facts import load_market
        from .spot164_band_inputs import sealed_banded_pilot
        market = load_market(root)
        pilot, _ = sealed_banded_pilot(market, row.family, row.scenario,
            root / ".maturin/q121-16-4/attempt-001/stage1-native-bands-v2")
        identity = market.identity
    elif row.profile == "stage2":
        from .stage2164_native_inputs import sources_and_pilot
        market, daily, pilot, _ = sources_and_pilot(row.family, row.scenario)
        identity = market.identity + ":" + daily.identity
    elif row.profile == "pre_expiry":
        from .stage3164_native_inputs import sources_and_pilot
        market, pilot, _ = sources_and_pilot(row.family, row.scenario)
        identity = market.identity
    elif row.profile == "clock_v2":
        from .clock164_inputs import corrected
        market, pilot, _ = corrected(row.family, row.scenario)
        identity = market.identity
    else:
        raise DimensionError("unregistered retained builder")
    factory = (lambda: None) if row.profile == "bands_v2" else pilot.new_strategy
    return Pilot(row, pilot.request, pilot.spec, factory, identity, canonical_json(pilot.decisions))

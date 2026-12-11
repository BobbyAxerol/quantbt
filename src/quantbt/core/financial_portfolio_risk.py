"""Read actual and bounded completion risk from one retained native owner."""

from dataclasses import dataclass
from typing import Literal

from ..contracts._shared import ContractError, content_digest


@dataclass(frozen=True, slots=True)
class FinancialPortfolioRiskPointV1:
    status: str
    available: bool
    profile_id: int | None
    profile_revision: int | None
    method: str | None
    margin_pool_id: int | None
    economic_nav: float | None
    eligible_collateral: float | None
    initial_margin: float | None
    maintenance_margin: float | None
    initial_shortfall: float | None
    maintenance_shortfall: float | None
    position_lots: tuple[tuple[int, int], ...]
    currency_exposures: tuple[tuple[int, float], ...]
    scenario_losses: tuple[tuple[int, float | None], ...]
    issues: tuple[str, ...]

    @property
    def liquidation_headroom(self) -> float | None:
        """Signed headroom for a qualified physical-account numerator."""
        if (not self.available or self.margin_pool_id is not None
                or self.eligible_collateral is None or self.maintenance_margin is None):
            return None
        return self.eligible_collateral - self.maintenance_margin


@dataclass(frozen=True, slots=True)
class FinancialPortfolioRiskPositionSideV1:
    """Signed native lots for one physical position within the selected account."""

    instrument: int
    position_side: Literal["net", "long", "short"]
    lots: int


@dataclass(frozen=True, slots=True)
class FinancialPortfolioHedgeRiskPointV1(FinancialPortfolioRiskPointV1):
    """A risk point with per-side lots and a compatible net projection."""

    position_side_lots: tuple[FinancialPortfolioRiskPositionSideV1, ...]


@dataclass(frozen=True, slots=True)
class FinancialPortfolioVenueLinearRiskPointV1(FinancialPortfolioRiskPointV1):
    venue_policy: str
    venue_source_sha256: str
    venue_policy_sha256: str
    venue_components: tuple[tuple[str, float], ...]

    @property
    def liquidation_headroom(self) -> None:
        """This profile qualifies admission. Liquidation has a separate gate."""
        return None


@dataclass(frozen=True, slots=True)
class FinancialPortfolioBinanceAccountRiskPointV1(FinancialPortfolioVenueLinearRiskPointV1):
    @property
    def liquidation_headroom(self) -> float | None:
        if not self.available or self.eligible_collateral is None or self.maintenance_margin is None:
            return None
        return self.eligible_collateral - 1.05 * self.maintenance_margin


@dataclass(frozen=True, slots=True)
class FinancialPortfolioBinanceHedgeRiskPointV1(FinancialPortfolioBinanceAccountRiskPointV1):
    position_side_lots: tuple[FinancialPortfolioRiskPositionSideV1, ...]


@dataclass(frozen=True, slots=True)
class FinancialPortfolioOkxOptionsRiskPointV1(FinancialPortfolioVenueLinearRiskPointV1):
    @property
    def liquidation_headroom(self) -> float | None:
        if not self.available or self.eligible_collateral is None or self.maintenance_margin is None:
            return None
        return self.eligible_collateral - self.maintenance_margin


@dataclass(frozen=True, slots=True)
class FinancialPortfolioOkxAccountRiskPointV1(FinancialPortfolioOkxOptionsRiskPointV1):
    grid_as_of_ns: int | None


@dataclass(frozen=True, slots=True)
class FinancialPortfolioCompletionV1:
    mask: int
    commitment_ids: tuple[int, ...]
    values: FinancialPortfolioRiskPointV1 | None
    rejection: str | None


@dataclass(frozen=True, slots=True)
class FinancialPortfolioAdverseComponentsV1:
    """Native componentwise extrema over the declared completion family."""

    status: str
    minimum_nav: float | None
    minimum_collateral: float | None
    maximum_initial_shortfall: float | None
    maximum_maintenance_shortfall: float | None
    maximum_currency_shortfall: float | None


@dataclass(frozen=True, slots=True)
class FinancialPortfolioRiskSnapshotV1:
    account: int
    as_of_ns: int
    valuation_as_of_ns: int | None
    risk_currency: int
    actual_price_basis: str
    source_sha256: str
    model_configuration_fingerprint: str | None
    actual: FinancialPortfolioRiskPointV1
    declared_all_completed: FinancialPortfolioCompletionV1
    declared_completion_paths: tuple[FinancialPortfolioCompletionV1, ...]
    adverse_components: FinancialPortfolioAdverseComponentsV1 | None
    completion_coverage: str
    venue_order_inclusive_status: str = "UNAVAILABLE_WITHOUT_QUALIFIED_VENUE_RULE"
    target_projected_status: str = "UNAVAILABLE_WITHOUT_EXECUTABLE_TARGET_EVIDENCE"
    schema: str = "quantbt.financial-portfolio-risk-snapshot.v1"

    @property
    def fingerprint(self):
        return content_digest(self)


def _point(snapshot, account):
    row = next((unit for unit in snapshot["units"] if unit["account"] == account), None)
    if row is None:
        raise ContractError("PORTFOLIO_RISK_SCOPE_MISSING", "account", "account is absent from the retained risk owner")
    positions = tuple(tuple(pair) for pair in row["position_lots"])
    sides = row.get("position_sides")
    point = FinancialPortfolioRiskPointV1
    extras = {}
    if sides is not None:
        net = {}
        physical = []
        for (instrument, lots), side in zip(positions, sides, strict=True):
            side = "net" if side is None else side
            if side not in ("net", "long", "short"):
                raise ContractError("PORTFOLIO_RISK_POSITION_SIDE", "position_sides",
                                    "unexpected side in the native risk report")
            physical.append(FinancialPortfolioRiskPositionSideV1(instrument, side, lots))
            net[instrument] = net.get(instrument, 0) + lots
        positions = tuple(sorted(net.items()))
        point = FinancialPortfolioHedgeRiskPointV1
        extras["position_side_lots"] = tuple(physical)
    if row["method"] in ("VenueLinear", "BinanceAccount", "OkxOptions", "OkxAccount"):
        point = {"BinanceAccount": (FinancialPortfolioBinanceAccountRiskPointV1 if sides is None
                                    else FinancialPortfolioBinanceHedgeRiskPointV1),
                 "OkxOptions": FinancialPortfolioOkxOptionsRiskPointV1,
                 "OkxAccount": FinancialPortfolioOkxAccountRiskPointV1,
                 "VenueLinear": FinancialPortfolioVenueLinearRiskPointV1}[row["method"]]
        extras.update(
            venue_policy=row["venue_policy"], venue_source_sha256=row["venue_source_sha256"],
            venue_policy_sha256=row["venue_policy_sha256"],
            venue_components=tuple(sorted(row.get("venue_components", {}).items())),
        )
        if row["method"] == "OkxAccount":
            extras["grid_as_of_ns"] = row.get("grid_as_of_ns")
    return point(status=row["status"], available=not row["flags"]["unavailable"],
        profile_id=row["profile_id"], profile_revision=row["profile_revision"], method=row["method"],
        margin_pool_id=row.get("margin_pool_id"), economic_nav=row["nav"], eligible_collateral=row["eligible_collateral"],
        initial_margin=row["initial_margin"], maintenance_margin=row["maintenance_margin"],
        initial_shortfall=row["initial_shortfall"], maintenance_shortfall=row["maintenance_shortfall"],
        position_lots=positions,
        currency_exposures=tuple(tuple(pair) for pair in row["currency_exposures"]),
        scenario_losses=tuple((scenario["scenario_id"], scenario["loss"]) for scenario in row["scenarios"]),
        issues=tuple(row["issues"]), **extras)


def _completion(path, account):
    snapshot = path["snapshot"]
    return FinancialPortfolioCompletionV1(path["completed_mask"], tuple(path["completed_commitments"]),
        None if snapshot is None else _point(snapshot, account), path["rejection"])


def _adverse(report, account):
    row = next((entry for entry in report["adverse"] if entry["account"] == account), None)
    if row is None:
        return None
    return FinancialPortfolioAdverseComponentsV1(row["status"], row["minimum_nav"], row["minimum_collateral"],
        row["maximum_initial_shortfall"], row["maximum_maintenance_shortfall"],
        row["maximum_currency_shortfall_risk_value"])


def financial_portfolio_risk_snapshot(result, *, account, required_profile=None, venue_evidence=None):
    """Project the stored native report with exact account and risk frontier."""
    if type(account) is not int or not 0 <= account < 2**32:
        raise ValueError("account requires an exact native uint32 identifier")
    if required_profile is not None and (type(required_profile) is not str or
            required_profile not in ("gross", "scenario", "venue_pm", "venue_linear", "binance_account_margin",
                                     "okx_options_margin", "okx_account_margin")):
        raise ValueError("unsupported required portfolio risk profile")
    if venue_evidence is not None:
        if required_profile != "venue_pm":
            raise ValueError("venue evidence requires the explicit venue_pm profile")
        from .venue_portfolio_margin import read_venue_portfolio_margin

        return read_venue_portfolio_margin(result, account=account, evidence=venue_evidence)
    if required_profile == "venue_pm":
        raise ContractError("PORTFOLIO_VENUE_PROFILE_REQUIRED", "required_profile",
                            "exact venue portfolio margin requires a qualified dated account and risk profile")
    report = result.native.risk_summary()
    if report is None or report.get("schema_version") != 1:
        raise ContractError("PORTFOLIO_RISK_REPORT_REQUIRED", "account", "request a supported native risk report")
    actual = _point(report["actual"], account)
    if actual.method is not None and actual.method.startswith("CrossScenario("):
        method = "scenario"
    else:
        method = "gross" if actual.margin_pool_id is not None else {
            "Gross": "gross", "Scenario": "scenario", "VenueLinear": "venue_linear",
            "BinanceAccount": "binance_account_margin",
            "OkxOptions": "okx_options_margin",
            "OkxAccount": "okx_account_margin",
        }.get(actual.method)
    if required_profile is not None and required_profile != method:
        raise ContractError("PORTFOLIO_RISK_PROFILE_MISMATCH", "required_profile",
                            "retained account uses a different risk method")
    paths = tuple(_completion(path, account) for path in report["completion_paths"])
    if not actual.available or any(path.values is not None and not path.values.available for path in paths):
        coverage = "UNAVAILABLE_OBSERVATIONS"
    elif paths and all(path.values is not None or path.rejection is not None for path in paths):
        coverage = "EXACT_DECLARED_COMPLETION_SUBSETS"
    else:
        coverage = "UNAVAILABLE_COMPLETION_PATHS"
    model_configuration = result.metadata.get("risk_configuration_json")
    return FinancialPortfolioRiskSnapshotV1(account=account, as_of_ns=report["as_of"],
        valuation_as_of_ns=result.metadata.get("valuation_asof_ns"),
        risk_currency=report["risk_currency"], actual_price_basis=report.get("actual_price_basis", "declared_risk_frame_v1"),
        source_sha256=content_digest(report),
        model_configuration_fingerprint=None if model_configuration is None else content_digest(model_configuration),
        actual=actual, declared_all_completed=_completion(report["projected"], account),
        declared_completion_paths=paths, adverse_components=_adverse(report, account), completion_coverage=coverage)

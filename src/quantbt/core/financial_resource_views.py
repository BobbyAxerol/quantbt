"""Read account-scoped resources from retained native observation snapshots."""

from dataclasses import dataclass
import math

from ..contracts._shared import ContractError, content_digest


@dataclass(frozen=True, slots=True)
class FinancialWalletResourceV1:
    currency: int
    quantum: str
    rounding: str
    available: int
    reserved: int
    locked: int
    principal: int
    interest: int
    receivable: int
    payable: int


@dataclass(frozen=True, slots=True)
class FinancialResourceRiskV1:
    status: str
    risk_currency: int | None = None
    profile_id: int | None = None
    profile_revision: int | None = None
    margin_pool: int | None = None
    e_collateral: float | None = None
    e_admit: float | None = None
    e_liq: float | None = None
    initial_requirement: float | None = None
    maintenance_requirement: float | None = None
    liquidation_headroom: float | None = None
    liquidation_ratio: float | None = None
    ratio_status: str = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class FinancialResourceSnapshotV1:
    account: int
    observation_index: int
    observation_kind: int
    sampled_at_ns: int
    economic_at_ns: int
    available_at_ns: int
    received_at_ns: int
    event_identity: tuple[int, int, int]
    history_complete: bool
    reporting_numeraire: str
    wallets: tuple[FinancialWalletResourceV1, ...]
    e_econ: float | None
    e_econ_status: str
    valuation_issues: tuple[str, ...]
    potential_credit_status: str
    withdrawable_status: str
    risk: FinancialResourceRiskV1
    schema: str = "quantbt.financial-resource-snapshot.v1"

    @property
    def fingerprint(self):
        return content_digest(self)


def _risk_view(result, account, history_complete, kind, sampled):
    if not history_complete or kind != 5 or sampled != result.metadata.get("valuation_asof_ns"):
        return FinancialResourceRiskV1("TERMINAL_ACTUAL_RISK_REQUIRED")
    report = result.native.risk_summary()
    if report is None:
        return FinancialResourceRiskV1("NO_RETAINED_RISK")
    if report["as_of"] != sampled or report.get("actual_price_basis") != "committed_carry_prices_v2":
        return FinancialResourceRiskV1("COMMITTED_RISK_BASIS_REQUIRED")
    matching = [row for row in report["actual"]["units"] if row["account"] == account]
    if len(matching) != 1:
        return FinancialResourceRiskV1("ACTUAL_RISK_SCOPE_UNAVAILABLE")
    unit, = matching
    key = dict(risk_currency=report["risk_currency"], profile_id=unit["profile_id"], profile_revision=unit["profile_revision"],
               e_collateral=unit["eligible_collateral"])
    if "margin_pool_id" in unit:
        return FinancialResourceRiskV1("POOL_REQUIREMENTS_ARE_SEPARATE", margin_pool=unit["margin_pool_id"], **key)
    if unit["method"] != "Gross":
        return FinancialResourceRiskV1("PROFILE_RESOURCE_RULE_UNAVAILABLE", **key)
    collateral, initial, maintenance = unit["eligible_collateral"], unit["initial_margin"], unit["maintenance_margin"]
    if unit["flags"]["unavailable"] or None in (collateral, initial, maintenance):
        return FinancialResourceRiskV1("ACTUAL_GROSS_RISK_UNAVAILABLE", **key)
    # The existing physical gross assessment bases both resource checks on
    # eligible collateral. Other account methods keep separate authorities.
    ratio = collateral / maintenance if maintenance > 0 else None
    ratio_status = "ZERO_REQUIREMENT" if ratio is None else "VALID"
    if ratio is not None and not math.isfinite(ratio):
        ratio, ratio_status = None, "RATIO_NUMERIC_UNAVAILABLE"
    return FinancialResourceRiskV1("QUALIFIED_PHYSICAL_GROSS", **key, e_admit=collateral, e_liq=collateral,
        initial_requirement=initial, maintenance_requirement=maintenance,
        liquidation_headroom=collateral - maintenance, liquidation_ratio=ratio,
        ratio_status=ratio_status)


def financial_resource_snapshot(result, *, account, observation=-1, include_risk=False):
    """Read this account's wallets and economic value at one native frontier."""
    if type(account) is not int or not 0 <= account < 2**32:
        raise ValueError("account requires an exact native uint32 identifier")
    if type(observation) is not int:
        raise TypeError("observation requires an exact integer index")
    if type(include_risk) is not bool:
        raise TypeError("include_risk must be an exact bool")
    history = result.observation_history
    if history is None or result.metadata.get("financial_observation_schema") != 1:
        raise ContractError("RESOURCE_HISTORY_REQUIRED", "observation", "request a native FinancialObservationPlan")
    size = history.validate_native_schema()
    if not -size <= observation < size:
        raise IndexError("native observation index is outside retained history")
    index = observation % size
    b = history.buffers
    lower, upper = map(int, b["account_offsets"][index:index + 2])
    account_rows = [row for row in range(lower, upper) if int(b["account_ids"][row]) == account]
    if len(account_rows) != 1:
        raise ContractError("RESOURCE_ACCOUNT_MISSING", "account", "account is absent from the native snapshot")
    account_row, = account_rows
    e_econ = float(b["account_nav"][account_row]) if bool(b["account_valid"][account_row]) else None
    units = {int(currency): (quantum, rounding) for currency, quantum, rounding in result.metadata["currency_units"]}
    wallets = []
    lower, upper = map(int, b["wallet_offsets"][index:index + 2])
    for row in range(lower, upper):
        wallet_account, currency = map(int, b["wallet_keys"][row])
        if wallet_account != account:
            continue
        if currency not in units:
            raise ContractError("RESOURCE_CURRENCY_UNBOUND", "currency", "native wallet has no declared quantum")
        counts = tuple(map(int, b["wallet_counts"][row]))
        wallets.append(FinancialWalletResourceV1(currency, *units[currency], *counts))
    sampled, economic, available, received = map(int, b["clocks"][index])
    kind = int(b["kinds"][index])
    risk = _risk_view(result, account, history.complete, kind, sampled) if include_risk else FinancialResourceRiskV1("NOT_REQUESTED")
    status = "UNAVAILABLE" if e_econ is None else "NEGATIVE" if e_econ < 0 else "VALID"
    return FinancialResourceSnapshotV1(account=account, observation_index=index, observation_kind=kind,
        sampled_at_ns=sampled, economic_at_ns=economic, available_at_ns=available, received_at_ns=received,
        event_identity=tuple(map(int, b["identities"][index])), history_complete=history.complete,
        reporting_numeraire=result.metadata["reporting_numeraire"], wallets=tuple(wallets),
        e_econ=e_econ, e_econ_status=status, valuation_issues=history.issues[index],
        potential_credit_status="UNAVAILABLE_WITHOUT_QUALIFIED_CREDIT_POLICY",
        withdrawable_status="UNAVAILABLE_WITHOUT_QUALIFIED_WITHDRAWAL_POLICY", risk=risk)

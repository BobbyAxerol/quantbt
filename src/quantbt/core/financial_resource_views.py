"""Read account-scoped resources from retained native observation snapshots."""

from dataclasses import dataclass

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
    withdrawable_status: str
    schema: str = "quantbt.financial-resource-snapshot.v1"

    @property
    def fingerprint(self):
        return content_digest(self)


def financial_resource_snapshot(result, *, account, observation=-1):
    """Read this account's wallets and economic value at one native frontier."""
    if type(account) is not int or not 0 <= account < 2**32:
        raise ValueError("account requires an exact native uint32 identifier")
    if type(observation) is not int:
        raise TypeError("observation requires an exact integer index")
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
    status = "UNAVAILABLE" if e_econ is None else "NEGATIVE" if e_econ < 0 else "VALID"
    return FinancialResourceSnapshotV1(account=account, observation_index=index, observation_kind=int(b["kinds"][index]),
        sampled_at_ns=sampled, economic_at_ns=economic, available_at_ns=available, received_at_ns=received,
        event_identity=tuple(map(int, b["identities"][index])), history_complete=history.complete,
        reporting_numeraire=result.metadata["reporting_numeraire"], wallets=tuple(wallets),
        e_econ=e_econ, e_econ_status=status, valuation_issues=history.issues[index],
        withdrawable_status="UNAVAILABLE_WITHOUT_QUALIFIED_WITHDRAWAL_POLICY")

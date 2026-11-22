"""Exact native-count episode attribution, not execution or PnL calculation.

Inputs are already committed position/realized deltas and joined fee facts.
The caller still owns request, scope, currency and full-population authority.
This projection alone cannot certify an executed-outcome source or an action.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from fractions import Fraction

from .outcome_source import OutcomeInvalid, OutcomeUnavailable


def _unsigned(value, name, bits=64):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise OutcomeInvalid("exact unsigned integer required: " + name)


def _signed(value, name):
    if type(value) is not int or not -(1 << 63) <= value < 1 << 63:
        raise OutcomeInvalid("exact signed native integer required: " + name)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialPositionFillV1:
    operation_id: int
    source_event_id: int
    account: int
    instrument: int
    currency: int
    economic_at: int
    available_at: int
    before_lots: int
    after_lots: int
    before_realized_count: int
    after_realized_count: int
    fees: tuple[tuple[int, int, int], ...] = ()
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        self.validate()

    def validate(self):
        if (
            type(self) is not FinancialPositionFillV1
            or type(self.schema_version) is not int
            or self.schema_version != 1
        ):
            raise OutcomeInvalid("exact financial position fill V1 required")
        for name in ("operation_id", "source_event_id"):
            _unsigned(getattr(self, name), name)
        for name in ("account", "instrument"):
            _unsigned(getattr(self, name), name, 32)
        _unsigned(self.currency, "currency", 16)
        for name in (
            "economic_at",
            "available_at",
            "before_lots",
            "after_lots",
            "before_realized_count",
            "after_realized_count",
        ):
            _signed(getattr(self, name), name)
        if self.economic_at > self.available_at:
            raise OutcomeInvalid(
                "actual fill cannot be available before its economic clock"
            )
        if self.before_lots == self.after_lots:
            raise OutcomeInvalid(
                "nonzero actual position delta required; not a correction/zero fill"
            )
        if type(self.fees) is not tuple:
            raise OutcomeInvalid("immutable recorded fee tuple required")
        sources = set()
        for row in self.fees:
            if type(row) is not tuple or len(row) != 3:
                raise OutcomeInvalid("exact currency/count/source fee row required")
            _unsigned(row[0], "fee currency", 16)
            _signed(row[1], "fee count")
            _unsigned(row[2], "fee source")
            if row[2] in sources:
                raise OutcomeInvalid(
                    "duplicate recorded fee source within one actual fill"
                )
            sources.add(row[2])
            if row[0] != self.currency:
                raise OutcomeUnavailable(
                    "mixed fee currency requires recorded conversion authority"
                )

    @property
    def fee_count(self):
        return sum(row[1] for row in self.fees)

    def __reduce__(self):
        self.validate()
        return (
            _restore_fill,
            (
                {
                    item.name: getattr(self, item.name)
                    for item in fields(self)
                    if item.init
                },
            ),
        )


def _restore_fill(values):
    return FinancialPositionFillV1(**values)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialPositionEpisodeV1:
    trade_id: str
    account: int
    instrument: int
    currency: int
    side: str
    opened_at_ns: int
    closed_at_ns: int | None
    close_sequence: int
    opening_operation_id: int
    closing_operation_id: int | None
    remaining_lots: int
    gross_count: int
    fee_count: Fraction
    close_transition: str | None

    def __post_init__(self):
        self.validate()

    def validate(self):
        for name in ("account", "instrument"):
            _unsigned(getattr(self, name), name, 32)
        _unsigned(self.currency, "currency", 16)
        _unsigned(self.opening_operation_id, "opening operation")
        _unsigned(self.close_sequence, "recorded projection sequence")
        _signed(self.opened_at_ns, "opening clock")
        _signed(self.remaining_lots, "remaining lots")
        if (
            type(self) is not FinancialPositionEpisodeV1
            or type(self.gross_count) is not int
            or type(self.fee_count) is not Fraction
            or type(self.side) is not str
            or self.side not in {"long", "short"}
            or type(self.trade_id) is not str
            or self.trade_id
            != f"financial:{self.account}:{self.instrument}:{self.opening_operation_id}"
        ):
            raise OutcomeInvalid(
                "exact native-count episode identity and amounts required"
            )
        if self.closed_at_ns is None:
            if (
                self.closing_operation_id is not None
                or self.close_transition is not None
                or self.remaining_lots == 0
                or (self.remaining_lots > 0) != (self.side == "long")
            ):
                raise OutcomeInvalid(
                    "open residual episode must remain explicitly open"
                )
        else:
            _signed(self.closed_at_ns, "closing clock")
            _unsigned(self.closing_operation_id, "closing operation")
            if (
                self.closed_at_ns < self.opened_at_ns
                or self.remaining_lots != 0
                or type(self.close_transition) is not str
                or self.close_transition not in {"FLAT", "REVERSAL"}
            ):
                raise OutcomeInvalid(
                    "closed episode needs its actual terminal transition"
                )

    @property
    def net_count(self):
        return Fraction(self.gross_count) - self.fee_count

    def to_metadata(self):
        self.validate()
        value = {item.name: getattr(self, item.name) for item in fields(self)}
        value["fee_count"] = _ratio(self.fee_count)
        value["net_count"] = _ratio(self.net_count)
        return value

    def __reduce__(self):
        self.validate()
        return (
            _restore_episode,
            ({item.name: getattr(self, item.name) for item in fields(self)},),
        )


def _restore_episode(values):
    return FinancialPositionEpisodeV1(**values)


def _ratio(value):
    return dict(numerator=value.numerator, denominator=value.denominator)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialEpisodeProjectionV1:
    currency: int
    episodes: tuple[FinancialPositionEpisodeV1, ...]
    fill_count: int
    terminal_positions: tuple[tuple[int, int, int, int], ...]

    def __post_init__(self):
        self.validate()

    def validate(self):
        _unsigned(self.currency, "currency", 16)
        _unsigned(self.fill_count, "fill count")
        if (
            type(self) is not FinancialEpisodeProjectionV1
            or type(self.episodes) is not tuple
            or any(
                type(row) is not FinancialPositionEpisodeV1
                or row.currency != self.currency
                for row in self.episodes
            )
            or type(self.terminal_positions) is not tuple
        ):
            raise OutcomeInvalid(
                "immutable homogeneous native-count projection required"
            )
        for row in self.episodes:
            row.validate()
        if len({row.trade_id for row in self.episodes}) != len(self.episodes):
            raise OutcomeInvalid("unique native episode identities required")
        seen = set()
        for row in self.terminal_positions:
            if type(row) is not tuple or len(row) != 4:
                raise OutcomeInvalid("unique exact terminal position rows required")
            _unsigned(row[0], "terminal account", 32)
            _unsigned(row[1], "terminal instrument", 32)
            _signed(row[2], "terminal lots")
            _signed(row[3], "terminal realized count")
            if row[:2] in seen:
                raise OutcomeInvalid("unique exact terminal position rows required")
            seen.add(row[:2])
        opened = [row for row in self.episodes if row.closed_at_ns is None]
        open_positions = {
            (row.account, row.instrument): row.remaining_lots for row in opened
        }
        if len(open_positions) != len(opened):
            raise OutcomeInvalid("multiple open episodes for one native position")
        if open_positions != {
            row[:2]: row[2] for row in self.terminal_positions if row[2]
        }:
            raise OutcomeInvalid(
                "open episode inventory differs from terminal positions"
            )

    @property
    def gross_count(self):
        return sum(row.gross_count for row in self.episodes)

    @property
    def fee_count(self):
        return sum((row.fee_count for row in self.episodes), Fraction())

    @property
    def net_count(self):
        return Fraction(self.gross_count) - self.fee_count

    def to_metadata(self):
        self.validate()
        return dict(
            schema="quantbt.financial.position_episode_projection.v1",
            schema_version=1,
            currency=self.currency,
            episodes=[row.to_metadata() for row in self.episodes],
            fill_count=self.fill_count,
            terminal_positions=[list(row) for row in self.terminal_positions],
            gross_count=self.gross_count,
            fee_count=_ratio(self.fee_count),
            net_count=_ratio(self.net_count),
            authority="NATIVE_FACT_PROJECTION_NOT_EXECUTED_SOURCE_OR_ACTION_BINDING",
        )

    def __reduce__(self):
        self.validate()
        return (
            _restore_projection,
            ({item.name: getattr(self, item.name) for item in fields(self)},),
        )


def _restore_projection(values):
    return FinancialEpisodeProjectionV1(**values)


@dataclass
class _Episode:
    fill: FinancialPositionFillV1
    opening_sequence: int
    gross: int = 0
    fee: Fraction = Fraction()

    def record(self, *, remaining, sequence=None, closing=None, transition=None):
        value = self.fill
        return FinancialPositionEpisodeV1(
            trade_id=f"financial:{value.account}:{value.instrument}:{value.operation_id}",
            account=value.account,
            instrument=value.instrument,
            currency=value.currency,
            side="long" if value.after_lots > 0 else "short",
            opened_at_ns=value.economic_at,
            closed_at_ns=None if closing is None else closing.economic_at,
            close_sequence=self.opening_sequence if sequence is None else sequence,
            opening_operation_id=value.operation_id,
            closing_operation_id=None if closing is None else closing.operation_id,
            remaining_lots=remaining,
            gross_count=self.gross,
            fee_count=self.fee,
            close_transition=transition,
        )


class _Projection:
    def __init__(self, currency, opening_positions):
        self.currency = currency
        self.positions = {}
        self.opening_realized = {}
        self.active = {}
        self.closed = []
        self.operations = set()
        self.last_economic = {}
        self.last_available = None
        self.fees = 0
        self.realized = 0
        if type(opening_positions) is not tuple:
            raise OutcomeInvalid("immutable opening position state required")
        for row in opening_positions:
            if type(row) is not tuple or len(row) != 4:
                raise OutcomeInvalid(
                    "exact opening account/instrument/lots/realized row required"
                )
            _unsigned(row[0], "opening account", 32)
            _unsigned(row[1], "opening instrument", 32)
            _signed(row[2], "opening lots")
            _signed(row[3], "opening realized count")
            if row[:2] in self.positions:
                raise OutcomeInvalid("duplicate opening position key")
            if row[2] != 0:
                raise OutcomeUnavailable(
                    "carry-in position requires its complete opening history"
                )
            self.positions[row[:2]] = (0, row[3])
            self.opening_realized[row[:2]] = row[3]

    def consume(self, value, sequence, opening_ns, closing_ns):
        if type(value) is not FinancialPositionFillV1:
            raise OutcomeInvalid("typed actual financial position fill required")
        value.validate()
        if value.currency != self.currency:
            raise OutcomeUnavailable(
                "mixed settlement currency requires conversion authority"
            )
        if value.operation_id in self.operations:
            raise OutcomeInvalid("duplicate actual operation identity")
        if not opening_ns <= value.economic_at <= value.available_at <= closing_ns:
            raise OutcomeInvalid(
                "actual financial fill outside the declared scope/horizon"
            )
        key = value.account, value.instrument
        if self.last_available is not None and value.available_at < self.last_available:
            raise OutcomeInvalid("committed availability order must be monotone")
        if value.economic_at < self.last_economic.get(key, value.economic_at):
            raise OutcomeUnavailable(
                "retrograde economic fills require restated physical chronology"
            )
        before = self.positions.get(key, (0, 0))
        if before != (value.before_lots, value.before_realized_count):
            raise OutcomeInvalid(
                "native position/realized before-state continuity mismatch"
            )
        gross = value.after_realized_count - value.before_realized_count
        fee = Fraction(value.fee_count)
        if value.before_lots == 0:
            if gross or key in self.active:
                raise OutcomeInvalid("opening position cannot realize old PnL")
            self.active[key] = _Episode(value, sequence, fee=fee)
        else:
            self._adjust(key, value, sequence, gross, fee)
        self.positions[key] = value.after_lots, value.after_realized_count
        self.operations.add(value.operation_id)
        self.last_economic[key] = value.economic_at
        self.last_available = value.available_at
        self.realized += gross
        self.fees += value.fee_count

    def _adjust(self, key, value, sequence, gross, fee):
        episode = self.active.get(key)
        if episode is None:
            raise OutcomeUnavailable(
                "actual episode opening history required for carried inventory"
            )
        before, after = value.before_lots, value.after_lots
        reversing = after != 0 and (before > 0) != (after > 0)
        if not reversing and abs(after) > abs(before) and gross:
            raise OutcomeInvalid("increasing a position cannot realize old PnL")
        # Rational allocation conserves native fee counts without per-leg rounding.
        closing_fee = (
            fee * Fraction(abs(before), abs(before) + abs(after)) if reversing else fee
        )
        episode.gross += gross
        episode.fee += closing_fee
        if after == 0 or reversing:
            self.closed.append(
                episode.record(
                    remaining=0,
                    sequence=sequence,
                    closing=value,
                    transition="REVERSAL" if reversing else "FLAT",
                )
            )
            del self.active[key]
            if reversing:
                self.active[key] = _Episode(value, sequence, fee=fee - closing_fee)

    def finish(self, fill_count):
        rows = [
            *self.closed,
            *(
                episode.record(remaining=self.positions[key][0])
                for key, episode in sorted(self.active.items())
            ),
        ]
        result = FinancialEpisodeProjectionV1(
            currency=self.currency,
            episodes=tuple(rows),
            fill_count=fill_count,
            terminal_positions=tuple(
                (a, i, lots, realized)
                for (a, i), (lots, realized) in sorted(self.positions.items())
            ),
        )
        terminal_delta = sum(
            realized - self.opening_realized.get(key, 0)
            for key, (_, realized) in self.positions.items()
        )
        if (
            result.gross_count != self.realized
            or self.realized != terminal_delta
            or result.fee_count != self.fees
            or result.net_count != self.realized - self.fees
        ):
            raise OutcomeInvalid("exact native realized/fee conservation failed")
        return result


def project_financial_position_episodes(
    fills, *, currency, opening_ns, closing_ns, opening_positions=()
):
    """Project declared native facts without matching prices or creating an account.

    `close_sequence` is the stable input position-journal ordinal, not a new
    venue/native event ID. Economic clocks define episode times; availability
    clocks limit which original facts may enter the declared observation scope.
    The caller must join every actual same-currency fee before this projection.
    """
    _unsigned(currency, "currency", 16)
    _signed(opening_ns, "opening scope")
    _signed(closing_ns, "closing scope")
    if type(fills) is not tuple or closing_ns < opening_ns:
        raise OutcomeInvalid(
            "immutable ordered fills and valid explicit scope required"
        )
    projection = _Projection(currency, opening_positions)
    for sequence, value in enumerate(fills):
        projection.consume(value, sequence, opening_ns, closing_ns)
    return projection.finish(len(fills))

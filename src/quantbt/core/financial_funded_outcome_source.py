"""Bind complete native paid-funding facts to the common financial outcome source."""

from dataclasses import InitVar, dataclass, field
import hashlib

from .financial_funding_attribution import FinancialCarryChronologyV1
from .financial_outcome_pages import _decode, _encode, collect_financial_audit_pages
from .financial_outcome_source import (
    FinancialOutcomeSourceV1,
    _limits,
    validate_financial_profile,
    validate_financial_result,
    validate_financial_units,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable
from .financial_actual_clock import FinancialClockBindingV2, METADATA_KEY, actual_clock_population


SCHEMA = "quantbt.native_currency.funded_outcomes.v1"
PRODUCER = "native_currency_funded_position_episodes_v1"


def _population(pages):
    return sum(len(rows) for _, rows in pages.section_rows), len(
        pages.metadata_json
    ) + sum(len(row) for _, rows in pages.section_rows for row in rows)


def _combined_bounds(base, chronology, clock=None):
    rows, size = _population(base.pages)
    trace_size = len(_encode(chronology._payload()))
    if clock is not None:
        from .financial_revision_source import _reads

        header = base.pages.metadata()
        reads, clock_rows, clock_size = actual_clock_population(clock, header['page_limits'])
        rows += clock_rows
        size += clock_size
        if 2 * (_reads(header) + reads) > base.limits[0]:
            raise OutcomeUnavailable('combined funding and clock exceeds two-pass page budget')
    if rows + chronology.visited > base.limits[1] or size + trace_size > base.limits[2]:
        raise OutcomeUnavailable(
            "combined financial pages and funding chronology exceed declared source limits"
        )


class _FundingClockProvenance:
    __slots__ = ('_clock_binding',)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialFundedOutcomeSourceV1(_FundingClockProvenance):
    base: FinancialOutcomeSourceV1
    chronology: FinancialCarryChronologyV1
    fixing_clock: InitVar[FinancialClockBindingV2 | None] = None
    producer: str = field(default=PRODUCER, init=False)
    schema: str = field(default=SCHEMA, init=False)
    result_identity: str = field(init=False)

    def __post_init__(self, fixing_clock):
        object.__setattr__(self, '_clock_binding', fixing_clock)
        self._fields()
        object.__setattr__(self, "result_identity", self._identity())

    def _fields(self):
        if (
            type(self) is not FinancialFundedOutcomeSourceV1
            or type(self.base) is not FinancialOutcomeSourceV1
            or type(self.chronology) is not FinancialCarryChronologyV1
        ):
            raise OutcomeInvalid(
                "exact typed funded source, base and chronology required"
            )
        if (
            type(self.producer) is not str
            or self.producer != PRODUCER
            or type(self.schema) is not str
            or self.schema != SCHEMA
        ):
            raise OutcomeInvalid("funded source schema/producer mismatch")
        self.base.validate()
        self.chronology.validate()
        header = self.pages.metadata()
        if header["groups"]["carry_package"]["status"] != "COMPLETE" or not (
            header["sections"].get("carry.entitlements", 0)
            or header["sections"].get("carry.funding_payments", 0)
        ):
            raise OutcomeUnavailable(
                "funded source requires complete retained entitlement/payment facts"
            )
        if self.chronology.closing_ns != self.binding.request.closing_ns:
            raise OutcomeInvalid(
                "funded source chronology differs from executed horizon"
            )
        if self.clock_binding is not None:
            if type(self.clock_binding) is not FinancialClockBindingV2 or self.clock_binding.executed != self.binding:
                raise OutcomeInvalid('same-clock funding must bind its original execution owner')
            self.clock_binding.validate()
            self.clock_binding.clock.bind_pages(self.pages)
        _combined_bounds(self.base, self.chronology, self.clock)

    @property
    def clock_binding(self):
        return self._clock_binding

    @property
    def clock(self):
        return None if self.clock_binding is None else self.clock_binding.clock

    @property
    def binding(self):
        return self.base.binding

    @property
    def pages(self):
        return self.base.pages

    @property
    def limits(self):
        return self.base.limits

    @property
    def currency_id(self):
        return self.base.currency_id

    @property
    def currency(self):
        return self.base.currency

    @property
    def quantum(self):
        return self.base.quantum

    @property
    def profile(self):
        return "funded_" + self.base.profile

    def _payload(self):
        payload = dict(
            schema=self.schema,
            producer=self.producer,
            base_identity=self.base.result_identity,
            chronology_identity=self.chronology.identity,
            validation_passes=2,
            chronology_buffer_reads=2,
        )
        if self.clock_binding is not None:
            payload['fixing_clock_identity'] = self.clock_binding.identity
        return payload

    def _identity(self):
        return hashlib.sha256(_encode(self._payload())).hexdigest()

    def validate(self):
        self._fields()
        if (
            type(self.result_identity) is not str
            or self._identity() != self.result_identity
        ):
            raise OutcomeInvalid("funded source identity mismatch")

    def to_metadata(self):
        self.validate()
        return dict(
            self._payload(),
            result_identity=self.result_identity,
            currency=self.currency,
            quantum=self.quantum,
            profile=self.profile,
            raw_capture=self.pages.to_metadata(),
            execution=self.binding.to_metadata(),
            chronology=dict(
                schema="quantbt.financial.carry_chronology.v1",
                identity=self.chronology.identity,
                rows=self.chronology.visited,
                columns=9,
                closing_ns=self.chronology.closing_ns,
                retention="COMPLETE_IMMUTABLE_SOURCE_NOT_DUPLICATED_IN_REPORT",
            ),
            limits=dict(
                maximum_total_page_reads=self.limits[0],
                maximum_combined_population_rows=self.limits[1],
                maximum_combined_snapshot_json_bytes=self.limits[2],
            ),
            authority="COMMITTED_NATIVE_FACTS_AND_PAID_FUNDING_NOT_ACTION_COMPLETION",
            account_nav_reconciled=False,
            capital_basis="OPENING_AVAILABLE_NATIVE_CURRENCY_COUNTS_NOT_FX_NAV",
        )

    def __reduce__(self):
        self.validate()
        return _restore, (self.base, self.chronology, self.result_identity, self.clock_binding)


def _restore(base, chronology, identity, clock_binding=None):
    value = FinancialFundedOutcomeSourceV1(base=base, chronology=chronology, fixing_clock=clock_binding)
    if type(identity) is not str or value.result_identity != identity:
        raise OutcomeInvalid("transported funded source identity mismatch")
    return value


def _chronology(native, binding, pages, limits):
    from .financial_carry_trace_count import retained_carry_trace_rows

    binding.validate_native(native)
    visited = retained_carry_trace_rows(native)
    count, size = _population(pages)
    if (
        visited > 200_000
        or count + visited > limits[1]
        or size + 18 * visited + 2 > limits[2]
    ):
        raise OutcomeUnavailable(
            "native funding chronology exceeds declared combined source limits"
        )
    raw = getattr(native, "carry_trace", None)
    if raw is None:
        raise OutcomeUnavailable("native carry chronology buffer is not retained")
    import numpy as np

    if (
        type(raw) is not np.ndarray
        or raw.ndim != 1
        or raw.dtype != np.dtype("int64")
        or raw.flags.writeable
    ):
        raise OutcomeInvalid(
            "native carry chronology requires a readonly one-dimensional int64 buffer without casting"
        )
    if raw.size != 9 * visited:
        raise OutcomeUnavailable(
            "complete native nine-column carry chronology is not retained"
        )
    chronology = FinancialCarryChronologyV1(
        flat=tuple(raw.tolist()), visited=visited, closing_ns=binding.request.closing_ns
    )
    binding.validate_native(native)
    return chronology


def _profile(metadata, source):
    validate_financial_profile(metadata, source.base)
    policy = metadata.get("funding_entitlement_policy")
    if policy not in {"historical_actual_lots_v1", "declared_timely_snapshot_phase_v1"}:
        raise OutcomeUnavailable(
            "funded source requires a declared native entitlement clock policy"
        )
    if policy != "historical_actual_lots_v1":
        rows = {row["event_id"]: row for row in source.chronology.rows()}
        if any(
            rows.get(row["entitlement_id"], {}).get("available_at")
            != rows.get(row["entitlement_id"], {}).get("economic_at")
            for row in source.pages.rows("carry.entitlements")
        ):
            raise OutcomeInvalid(
                "late entitlement contradicts declared timely funding policy"
            )


def _same_clock_fill(source):
    trace = {row['event_id']: row['economic_at'] for row in source.chronology.rows()}
    clocks = {(row['account'], row['instrument'], trace.get(row['entitlement_id']))
              for row in source.pages.rows('carry.entitlements')}
    return any(row['kind'] == 'PositionFill' and (row['account'], row['instrument'], row['economic_at']) in clocks
               for row in source.pages.rows('account.operations'))


def build_funded_financial_outcome_source(result, binding, *, limits):
    _limits(limits)
    if limits[0] < 2:
        raise OutcomeUnavailable(
            "funded outcomes require two complete fact-reading passes"
        )
    metadata = validate_financial_result(result, binding, funded=True)
    reader = getattr(result.native, "financial_audit_page_v1", None)
    if not callable(reader):
        raise OutcomeUnavailable("funded source lacks its native audit fact reader")
    pages = collect_financial_audit_pages(
        _decode(binding.audit_header_json),
        reader,
        maximum_pages=limits[0] // 2,
        maximum_rows=limits[1],
        maximum_bytes=limits[2],
    )
    currencies = pages.rows("account.plan_currencies")
    if len(currencies) != 1:
        raise OutcomeUnavailable(
            "funded outcomes need recorded conversion authority for multiple currencies"
        )
    currency = currencies[0]["currency"]
    validate_financial_units(metadata, pages, currency)
    base = FinancialOutcomeSourceV1(
        binding=binding, pages=pages, currency_id=currency, limits=limits
    )
    source = FinancialFundedOutcomeSourceV1(
        base=base, chronology=_chronology(result.native, binding, pages, limits)
    )
    _profile(metadata, source)
    if any(row['kind']=='Correction' for row in pages.rows('account.operations')):
        from .financial_revision_source import build_revision_source, FinancialRevisionSourceV1
        from .financial_funded_revision import FinancialFundedRevisionSourceV1
        revision=build_revision_source(result,base)
        if type(revision) is not FinancialRevisionSourceV1:
            raise OutcomeUnavailable('funded correction requires committed revised native capture')
        clock=metadata.get(METADATA_KEY)
        if clock is not None:
            if type(clock) is not FinancialClockBindingV2:
                raise OutcomeInvalid('typed originally captured financial clock binding required')
            from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2
            clock.validate_native(result.native)
            return FinancialFundedRevisionSourceV2(funded=source,revision=revision,clock_binding=clock)
        status=metadata.get('financial_actual_clock_status_v2')
        if type(status) is dict and status.get('status')=='INVALID':
            raise OutcomeInvalid('original financial clock capture is invalid: '+str(status.get('reason')))
        return FinancialFundedRevisionSourceV1(funded=source,revision=revision)
    if _same_clock_fill(source):
        clock = metadata.get(METADATA_KEY)
        if clock is not None:
            return FinancialFundedOutcomeSourceV1(base=base, chronology=source.chronology, fixing_clock=clock)
        status = metadata.get('financial_actual_clock_status_v2')
        if type(status) is dict:
            error = OutcomeInvalid if status.get('status') == 'INVALID' else OutcomeUnavailable
            raise error('same-clock funding needs its original native dispatch: ' + str(status.get('reason')))
    return source


def validate_funded_native_facts(result, source):
    if type(source) is not FinancialFundedOutcomeSourceV1:
        raise OutcomeInvalid("exact bound funded outcome source required")
    source.validate()
    metadata = validate_financial_result(result, source.binding, funded=True)
    validate_financial_units(metadata, source.pages, source.currency_id)
    _profile(metadata, source)
    reader = getattr(result.native, "financial_audit_page_v1", None)
    if not callable(reader):
        raise OutcomeUnavailable("funded source lacks its native retained-fact reader")
    current = collect_financial_audit_pages(
        _decode(source.binding.audit_header_json),
        reader,
        maximum_pages=source.limits[0] // 2,
        maximum_rows=source.limits[1],
        maximum_bytes=source.limits[2],
    )
    chronology = _chronology(result.native, source.binding, current, source.limits)
    if (
        current.identity != source.pages.identity
        or chronology.identity != source.chronology.identity
    ):
        raise OutcomeInvalid(
            "native funding pages or chronology differ from bound source content"
        )
    if source.clock_binding is not None:
        if metadata.get(METADATA_KEY) != source.clock_binding:
            raise OutcomeInvalid('funding outcome clock differs from the captured result')
        source.clock_binding.validate_native(result.native)
    _combined_bounds(source.base, chronology, source.clock)
    return metadata

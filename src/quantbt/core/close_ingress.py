"""Explicit close ingress on the existing chronological account/path owner."""
from dataclasses import dataclass,replace
import hashlib,json
from .event_chronology_contract import ChronologicalOHLCV1
from .generated_close_ingress_contracts import CLOSE_INGRESS_BUNDLE_FINGERPRINT,CLOSE_INGRESS_CLOCK_SPEC_JSON

EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL='event_lifecycle_v5_close_chronological'


def close_ingress_clock_spec():
    value=json.loads(CLOSE_INGRESS_CLOCK_SPEC_JSON)
    value['phase_sequence']=tuple(value['phase_sequence'])
    return value


@dataclass(frozen=True,slots=True)
class CloseIngressOHLCV1(ChronologicalOHLCV1):
    """New commands enter after funding/standing close orders, never earlier."""
    @property
    def fingerprint(self):
        base=ChronologicalOHLCV1.fingerprint.fget(self)
        value=dict(contract_id=EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL,
            bundle=CLOSE_INGRESS_BUNDLE_FINGERPRINT,base_profile=base)
        return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

    def to_metadata(self):
        value=ChronologicalOHLCV1.to_metadata(self)
        value.update(schema_version='chronological-close-ingress-profile-v1',
            contract_id=EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL,
            bundle_fingerprint=CLOSE_INGRESS_BUNDLE_FINGERPRINT,command_ingress='close_after_funding_and_standing_orders',
            new_command_history='remaining_close_point_only')
        return value


@dataclass(frozen=True,slots=True)
class LegacyOrderMigrationV1:
    commands: tuple
    dispositions: tuple
    chronology: ChronologicalOHLCV1
    source_contract: str
    timestamp_role: str
    source_commands: tuple
    calendar_ns: tuple


def migrate_legacy_order_commands(commands,calendar,*,source_contract,timestamp_role,opening_ns,path):
    """Migrate exact close labels and retain non-executable rows with their source clocks."""
    import pandas as pd
    from .orders import OrderCommand
    if source_contract not in ('event_lifecycle_v2_next_bar_close','event_lifecycle_v3_next_open'):
        raise ValueError('migration requires an explicit frozen V2 or V3 source contract')
    if timestamp_role not in ('effective_bar_label','observed_close'):
        raise ValueError('explicit timestamp_role required; effective orders must not be shifted twice')
    idx=pd.DatetimeIndex(calendar).as_unit('ns')
    if idx.tz is None or not idx.is_monotonic_increasing or not idx.is_unique:
        raise ValueError('migration requires a strictly ordered UTC reporting calendar')
    idx=idx.tz_convert('UTC')
    profile_type=CloseIngressOHLCV1 if source_contract=='event_lifecycle_v2_next_bar_close' else ChronologicalOHLCV1
    profile=profile_type(tuple(opening_ns),path)
    if len(profile.opening_ns)!=len(idx):raise ValueError('migration opening clocks must align with reporting closes')
    profile.validate_calendar(idx)
    source_commands=tuple(commands)
    migrated=[];dispositions=[]
    for original,command in enumerate(source_commands):
        if type(command) is not OrderCommand:raise TypeError('migration requires canonical lifecycle commands')
        clock=pd.Timestamp(command.timestamp)
        if clock.tz is None:raise ValueError('migration timestamps require explicit timezone; no implicit localization')
        clock=clock.tz_convert('UTC')
        bar = int(idx.searchsorted(clock, side="left"))
        if bar == len(idx):
            reason = "OUTSIDE_TAPE"
        elif idx[bar] != clock:
            reason = "INITIAL_SNAPSHOT_NOT_EXECUTABLE" if bar == 0 else "SOURCE_CLOCK_NOT_ON_CALENDAR"
        else:
            # A validated calendar places the next opening at or after the
            # observed close, including adjacent bars that share a boundary.
            bar += int(timestamp_role == "observed_close")
            if bar == len(idx):
                reason = "OUTSIDE_TAPE"
            elif bar == 0:
                reason = "INITIAL_SNAPSHOT_NOT_EXECUTABLE"
            else:
                reason = "MIGRATED"
                migrated.append(replace(command, timestamp=idx[bar]))
        dispositions.append((original, int(clock.value), bar, reason))
    return LegacyOrderMigrationV1(tuple(migrated),tuple(dispositions),profile,source_contract,timestamp_role,
        source_commands,tuple(map(int,idx.asi8)))

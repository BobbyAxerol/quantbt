from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, InMemoryEvidenceSource, QuantBTDiagnostics, bind_regime_evidence_source
from quantbt.diagnostics.apf.errors import ResourceLimit
from quantbt.diagnostics.regime_opportunity import SCHEMA
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record


def control(*, duplicate=False, residual=0, revised_forecast=5):
    events = []

    def add(root, kind, clock, *, ready=None, **facts):
        source = f"development-event-{len(events)}"
        events.append(dict(id=source, sequence=len(events), root=root, kind=kind, observed_ns=clock,
                           available_ns=clock if ready is None else ready, source=source, facts=facts))

    def root(key, clock, expiry, *, predecessor=None, environment=True, policy=True, forecast=None):
        add(key, "GENESIS" if predecessor is None else "REOPEN", clock, revision=key + "-1",
            predecessor=predecessor, expires_ns=expiry, environment=environment, policy=policy, regime="A",
            target=dict(spot=2, hedge=20), forecast=forecast)

    root("winner", 1, 35, forecast=8)
    root("unwound", 2, 29, forecast=revised_forecast)
    root("skipped", 3, 20, policy=False)
    root("missing", 4, 40, environment=False)
    root("censored", 5, 90, policy=False)
    for clock in range(2, 21):
        add("winner", "REFRESH", clock, revision=f"winner-{clock}")
    add("winner", "ARRIVAL", 3, quote_ns=2, prices=dict(spot=100, hedge=10), capacity=dict(spot=2, hedge=20))
    add("winner", "ORDER", 4, order="spot-1", leg="spot", quantity=2, replaces=None)
    add("winner", "CANCEL", 5, order="spot-1")
    add("winner", "ORDER", 6, order="spot-2", leg="spot", quantity=2, replaces="spot-1")
    add("winner", "FILL", 7, order="spot-2", quantity=2)
    add("winner", "ORDER", 8, order="hedge-1", leg="hedge", quantity=20, replaces=None)
    add("winner", "FILL", 15, ready=24, order="hedge-1", quantity=20)
    add("winner", "TERMINAL", 16, ready=25, disposition="COMPLETE")
    add("skipped", "TERMINAL", 20, disposition="NO_TRADE")
    root("reopened", 21, 78, predecessor="skipped", policy=False)
    add("unwound", "ARRIVAL", 21, quote_ns=20, prices=dict(spot=102, hedge=11), capacity=dict(spot=2, hedge=0))
    add("unwound", "ORDER", 22, order="spot-partial", leg="spot", quantity=2, replaces=None)
    add("unwound", "FILL", 23, order="spot-partial", quantity=1)
    add("unwound", "CANCEL", 24, order="spot-partial")
    add("unwound", "UNWIND_ORDER", 30, order="unwind", leg="spot", quantity=1, replaces=None)
    add("unwound", "UNWIND_FILL", 31, order="unwind", quantity=1)
    add("unwound", "TERMINAL", 31, disposition="UNWOUND")
    add("censored", "TERMINAL", 60, disposition="RIGHT_CENSORED")
    for key, price, fees, carry, cash, liability in (
            ("winner", 11, -2, 1, 1, 0), ("unwound", -15, -4, -1, -1, 3),
            ("skipped", 0, 0, 0, 0, 0), ("reopened", 0, 0, 0, 0, 0), ("censored", 0, 0, 0, 0, 0)):
        add(key, "ECONOMICS", 60, ready=64, price_mtm=price, fees=fees, recognized_carry=carry,
            net=price + fees + carry + (residual if key == "unwound" else 0), cash_settled=cash,
            obligations=liability, reference_net=0)
    if duplicate:
        events.extend(list(events[5:24]))
    return dict(schema=SCHEMA, definition=dict(
        revision="development-root-policy-v1", account="development-control", profile="synthetic-registered-package",
        currency="USD", price_basis="registered-native-quote-and-MTM", risk_unit="one-package",
        leg_units=dict(spot="asset", hedge="contracts"), published_ns=-1, horizon_ns=60,
        environment_ref="external-board-v1", policy_ref="trade-filter-v1", reference_ref="same-horizon-no-trade-v1"),
        events=events)


def request(root, source, known=19):
    path = root / "registered-opportunities.json"
    artifact = Record.of(source)
    path.write_text(artifact.payload)
    witness = bind_regime_evidence_source(artifact.identity, role="synthetic", start_ns=0, end_ns=60, ready_ns=65)
    access = AccessPolicy("lifecycle-check", ("synthetic",), (witness.manifest_id,), 65, "diagnostic")
    catalog = EvidenceCatalog((Source("opportunity", str(path), artifact.identity, path.stat().st_size, witness),), access)
    return dict(access=access, context=None, catalog=catalog, evidence_ref=catalog.ref("opportunity"),
                opportunity_as_known_ns=known)


def test_cutoff_denominators_quantity_and_all_origin_economics(tmp_path):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    report = service.analyze_regime_mechanism(**request(tmp_path, control(duplicate=True))).data
    early, mature = report["as_known"], report["matured"]
    assert early["registered"]["roots"] == ["winner", "unwound", "skipped", "missing", "censored"]
    assert early["registered"]["outcomes"]["PENDING"] == 5
    assert early["registered"]["all_origin_net"] is None
    assert len(early["roots"][0]["fills"]) == 1
    assert mature["eligibility"] == dict(intersection=["winner", "unwound"],
                                        environment_only=["skipped", "censored", "reopened"],
                                        policy_only=["missing"], neither=[])
    assert mature["environment"]["roots"] == ["winner", "unwound", "skipped", "censored", "reopened"]
    assert mature["environment"]["mature"] == 4
    assert mature["environment"]["scored"] == 3
    assert mature["environment"]["scored_completion_rate"] == pytest.approx(1/3)
    assert mature["environment"]["complete_only_net"] == 10
    assert mature["environment"]["all_origin_net"] == -10
    assert mature["environment"]["difference"] == -10
    assert mature["policy"]["all_origin_net"] is None
    assert mature["registered"]["outcomes"]["MISSING"] == 1
    winner, unwound, skipped, _, censored, reopened = mature["roots"]
    assert len(winner["revisions"]) == 20
    assert len(winner["orders"]) == 3
    assert len(winner["fills"]) == 2
    assert winner["orders"][1]["replaces"] == "spot-1"
    assert winner["quantities"]["hedge"]["filled"] == 20
    assert winner["economics"]["cash_settled"] == 1
    assert unwound["forecast"] == 5
    assert unwound["arrival"][0]["facts"]["capacity"]["hedge"] == 0
    assert unwound["quantities"]["spot"] == dict(requested=2, filled=1, by_deadline=1, remaining=1, unwound=1)
    assert unwound["economics"]["obligations"] == 3
    assert unwound["disposition"] == "UNWOUND"
    assert unwound["bridge_status"] == "UNALLOCATED_OR_MODELLED_DIFFERENCE"
    assert not skipped["orders"] and skipped["disposition"] == "NO_TRADE"
    assert censored["disposition"] == "RIGHT_CENSORED"
    assert reopened["predecessor"] == "skipped" and reopened["disposition"] == "PENDING"
    assert service.work["financial_replays"] == 0


def test_duplicate_and_future_report_leave_past_view_unchanged(tmp_path):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    baseline = service.analyze_regime_mechanism(**request(tmp_path, control())).data
    duplicate = service.analyze_regime_mechanism(**request(tmp_path, control(duplicate=True))).data
    future = service.analyze_regime_mechanism(**request(tmp_path, control(residual=2))).data
    assert duplicate["matured"] == baseline["matured"]
    assert future["as_known"] == baseline["as_known"]
    assert future["matured"]["environment"]["all_origin_net"] is None
    assert future["matured"]["roots"][1]["economics"]["residual"] == 2


@pytest.mark.parametrize("cancel_clock", [22, 23])
@pytest.mark.parametrize("cancel_first", [True, False], ids=["cancel-known-first", "fill-known-first"])
def test_fill_at_or_after_effective_cancel_is_rejected(tmp_path, cancel_clock, cancel_first):
    source = control()
    cancel = next(row for row in source["events"] if row["kind"] == "CANCEL"
                  and row["facts"]["order"] == "spot-partial")
    fill = next(row for row in source["events"] if row["kind"] == "FILL"
                and row["facts"]["order"] == "spot-partial")
    cancel.update(observed_ns=cancel_clock, available_ns=24 if cancel_first else 26)
    fill["available_ns"] = 26 if cancel_first else 23
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    with pytest.raises(ValueError, match="cancel|valid prior same-root child order"):
        service.analyze_regime_mechanism(**request(tmp_path, source))


def test_distinct_earlier_cancel_cannot_overwrite_known_cancel(tmp_path):
    source = control()
    cancel = next(row for row in source["events"] if row["kind"] == "CANCEL"
                  and row["facts"]["order"] == "spot-1")
    source["events"].append(dict(cancel, id="other-cancel", source="other-cancel", sequence=len(source["events"]),
                                 observed_ns=4, available_ns=9))
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    with pytest.raises(ValueError, match="distinct cancel"):
        service.analyze_regime_mechanism(**request(tmp_path, source))


def test_pre_cancel_fill_can_be_known_after_cancel_receipt(tmp_path):
    source = control()
    cancel = next(row for row in source["events"] if row["kind"] == "CANCEL"
                  and row["facts"]["order"] == "spot-partial")
    # An identical retry is one evidence event, even for a cancel.
    source["events"].append(dict(cancel))
    fill = next(row for row in source["events"] if row["kind"] == "FILL"
                and row["facts"]["order"] == "spot-partial")
    fill["available_ns"] = 27
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    report = service.analyze_regime_mechanism(**request(tmp_path, source, known=25)).data
    early, mature = (next(root for root in report[view]["roots"] if root["id"] == "unwound")
                     for view in ("as_known", "matured"))
    assert early["orders"][0]["cancel"] == cancel
    assert not early["fills"]
    assert early["quantities"]["spot"]["filled"] == 0
    assert mature["fills"][0]["id"] == fill["id"]
    assert mature["orders"][0]["cancel"] == cancel
    assert mature["quantities"]["spot"]["filled"] == 1
    assert mature["disposition"] == "UNWOUND"


@pytest.mark.parametrize("terminal_ready", [23, 25], ids=["terminal-known-first", "fill-known-first"])
def test_complete_cannot_use_a_post_terminal_fill(tmp_path, terminal_ready):
    source = control()
    terminal = next(row for row in source["events"] if row["root"] == "winner" and row["kind"] == "TERMINAL")
    terminal.update(observed_ns=14, available_ns=terminal_ready)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    with pytest.raises(ValueError, match="completion clock"):
        service.analyze_regime_mechanism(**request(tmp_path, source, known=26))


def test_same_clock_completion_retains_a_later_protective_unwind(tmp_path):
    source = control()
    rows = source["events"]
    terminal = next(row for row in rows if row["root"] == "winner" and row["kind"] == "TERMINAL")
    terminal["observed_ns"] = 15
    rows.append(dict(id="winner-protection", sequence=len(rows), root="winner", kind="UNWIND_ORDER",
                     observed_ns=36, available_ns=36, source="protection-order",
                     facts=dict(order="winner-protective-order", leg="spot", quantity=1, replaces=None)))
    rows.append(dict(id="winner-protected", sequence=len(rows), root="winner", kind="UNWIND_FILL",
                     observed_ns=37, available_ns=38, source="protection-fill",
                     facts=dict(order="winner-protective-order", quantity=1)))
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    report = service.analyze_regime_mechanism(**request(tmp_path, source, known=23)).data
    past = report["as_known"]["roots"][0]
    final = report["matured"]["roots"][0]
    assert past["disposition"] == "PENDING"
    assert final["disposition"] == "COMPLETE"
    assert final["quantities"]["hedge"]["by_deadline"] == 20
    assert final["quantities"]["spot"]["unwound"] == 1
    assert final["fills"][-1]["id"] == "winner-protected"
    assert service.work["financial_replays"] == 0


@pytest.mark.parametrize(("event_match", "update", "error"), [
    (("reopened", "REOPEN"), {"observed_ns": 19}, "expired predecessor"),
    (("winner", "FILL"), {"facts": {"order": "spot-2", "quantity": 3}}, "exceeds"),
    (("winner", "TERMINAL"), {"available_ns": 18}, "ratios"),
    (("winner", "ARRIVAL"), {"facts": {"quote_ns": 7, "prices": {"spot": 1, "hedge": 1},
                                      "capacity": {"spot": 1, "hedge": 1}}}, "eligible window"),
])
def test_invalid_lineage_cannot_enter_either_review(tmp_path, event_match, update, error):
    source = control()
    next(row for row in source["events"] if (row["root"], row["kind"]) == event_match).update(update)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    with pytest.raises(ValueError, match=error):
        service.analyze_regime_mechanism(**request(tmp_path, source))


def test_grant_before_read_resource_limits_and_conflicting_duplicate(tmp_path):
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    source = control()
    query = request(tmp_path, source)
    with pytest.raises(PermissionError, match="future or immature"):
        service.analyze_regime_mechanism(**dict(query, access=replace(query["access"], cutoff_ns=64)))
    with pytest.raises(PermissionError, match="role/manifest"):
        service.analyze_regime_mechanism(**dict(query, access=replace(query["access"], manifests=("revoked",))))
    service.budget = replace(service.budget, max_rows=2)
    with pytest.raises(ResourceLimit, match="row budget"):
        service.analyze_regime_mechanism(**query)
    service.budget = replace(service.budget, max_rows=100)
    source["events"].append(dict(source["events"][0], source="conflict"))
    with pytest.raises(ValueError, match="conflicting duplicate"):
        service.analyze_regime_mechanism(**request(tmp_path, source))


def test_opportunity_output_budget_precedes_record_validation(tmp_path, monkeypatch):
    from quantbt.diagnostics import regime_opportunity

    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    query = request(tmp_path, control(duplicate=True))
    baseline = service.analyze_regime_mechanism(**query)
    size = len(baseline.payload.encode())
    assert size == 25915
    assert baseline.identity == "02074d92d29b5b415284f8f80a34dabbd1a7d8027d20496eca4f4f7b3961a4f2"
    assert sum(row["bytes"] for row in query["catalog"].manifest.data["sources"]) < size - 1
    service.budget = replace(service.budget, max_total_bytes=size)
    assert service.analyze_regime_mechanism(**query) == baseline

    def unexpected_validation(*args, **kwargs):
        pytest.fail("over-budget opportunity report reached Record validation")

    class UnexpectedRecord:
        __new__ = staticmethod(unexpected_validation)
        of = staticmethod(unexpected_validation)

    monkeypatch.setattr(regime_opportunity, "Record", UnexpectedRecord)
    service.budget = replace(service.budget, max_total_bytes=size - 1)
    with pytest.raises(ResourceLimit, match="opportunity lifecycle output byte budget exceeded"):
        service.analyze_regime_mechanism(**query)


def test_opportunity_view_bytes_are_admitted_before_building_the_next_view(tmp_path, monkeypatch):
    from quantbt.diagnostics import regime_opportunity

    source = control()
    seed = source["events"][0]
    source["events"] = [dict(seed, id=f"i{number}", root=f"r{number}", sequence=number, source="b",
                             facts=dict(seed["facts"], revision="r", regime="đ")) for number in range(32)]
    source["definition"]["account"] = "tài khoản"
    query = request(tmp_path, source)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(()))
    service.budget = replace(service.budget, max_total_bytes=62216)
    baseline = service.analyze_regime_mechanism(**query)
    assert len(baseline.payload.encode("utf-8")) == 62216
    assert baseline.identity == "6b2ed8e2d5f6fe9ea4e7c944d9e41e3f628d26c9229ef55f7f41a69bcac7146d"
    assert len(baseline.data["as_known"]["roots"]) == len(baseline.data["matured"]["roots"]) == 32

    view = regime_opportunity._view

    def known_view_only(events, definition, cutoff):
        assert cutoff == 19, "an over-budget first view must not build the matured view"
        return view(events, definition, cutoff)

    monkeypatch.setattr(regime_opportunity, "_view", known_view_only)
    service.budget = replace(service.budget, max_total_bytes=30000)
    with pytest.raises(ResourceLimit, match="opportunity lifecycle output byte budget exceeded"):
        service.analyze_regime_mechanism(**query)

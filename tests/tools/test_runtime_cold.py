"""Cold audit of the one saved P-EXEC return; no account or output mutation."""
import copy
from dataclasses import replace
import json

import pytest

from tools.q121_runtime import runtime_cold as controller
from tools.q121_runtime import runtime_pexec as runtime


def saved_packet():
    output = controller.OLD / "output-pexec/pexec"
    saved = json.loads((output / "packet-saved.json").read_bytes())
    assert saved["manifest_sha256"] == "e72c4d67d5f927522b9a83e2102f952f25120d2911f284839eda3fee7c2df081"
    return runtime._support("limited165.packets").read_packet(
        output / "packet", manifest_sha256=saved["manifest_sha256"])


def test_saved_full_packet_passes_all_accounting_and_source_checks():
    packet = saved_packet()
    result = runtime.validate_packet(packet, runtime._sealed()[0])
    assert result["status"] == "PASS" and len(result["fills"]) == 3
    assert (result["cash_count"], result["base_count"], result["nav_count"]) == (19489, 5, 19989)
    masks = runtime._rows(packet.result.native.order_execution.liquidity, "level_valid")
    assert [row["valid"] for row in masks] == [False, True, False, False, True, False]


@pytest.mark.parametrize("field,index,expected", [
    ("level_valid", 0, "final book identity/validity"),
    ("level_valid", 1, "final book identity/validity"),
    ("level_keys", 1, "final book identity/validity"),
    ("level_values", 1, "complete final source book"),
    ("level_values", 2, "complete final source book"),
    ("level_values", 4, "complete final source book"),
])
def test_saved_packet_corruptions_still_fail_closed(field, index, expected):
    packet = saved_packet()
    result = copy.deepcopy(packet.result)
    book = result.native.order_execution.liquidity
    values = getattr(book, field).copy()
    values[index] = not bool(values[index]) if field == "level_valid" else int(values[index]) + 1
    setattr(book, field, values)
    with pytest.raises(ValueError, match=expected):
        runtime.validate_packet(replace(packet, result=result), runtime._sealed()[0])


def test_controller_never_admits_pexec_or_stage():
    for kind in ("pexec", "stage-wheel", "stage-sdist"):
        with pytest.raises(Exception, match="COLD_EXPLICIT_WORK_NO_PEXEC_RETRY"):
            controller.admission(kind, {}, controller.d.START)


def test_controller_retains_absolute_deadline_and_original_one_account_debit():
    assert (controller.d.START, controller.d.DEADLINE) == (1794590349, 1794593949)
    assert controller.prior_cost() >= 31.421745894
    assert json.loads((controller.OLD / "output-pexec/pexec/intent.json").read_bytes())["native_accounts"] == 1
    assert controller.d.ORDER.index("cold") < controller.d.ORDER.index("identity-wheel")
    assert controller.d.ORDER.index("identity-sdist") < controller.d.ORDER.index("installed-wheel")


def test_controller_rejects_failure_or_missing_gate_before_any_next_work():
    with pytest.raises(Exception, match="COLD_FIRST_ERROR_STOP"):
        controller.admission("pure", {"collect": dict(status="FAIL_RETAINED", seconds=0)}, controller.d.START)
    with pytest.raises(Exception, match="COLD_NO_RETRY_OR_MISSING_GATE"):
        controller.admission("installed-wheel", {}, controller.d.START)

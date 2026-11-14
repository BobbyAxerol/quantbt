from copy import deepcopy
import json
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime.packet_public import codec, codec_v2, requests
from tools.q121_runtime.packet_public.frontier_columns import FrontierColumnsV2, TAG, FIELDS
from tools.q121_runtime.packet_public.synthetic import frontier, codec_result
from tools.q121_runtime.limited165 import packets


def canonical(item):
    if type(item) is np.ndarray:
        return (item.dtype.str, item.shape, item.tobytes())
    if type(item) is SimpleNamespace:
        return {key: canonical(value) for key, value in vars(item).items()}
    if type(item) is dict:
        return {key: canonical(value) for key, value in item.items()}
    if type(item) in (list, tuple):
        return [canonical(value) for value in item]
    return item


def direct(rows):
    arrays = []
    encoded = FrontierColumnsV2().capture(rows, lambda value: arrays.append(value) or {"$array": len(arrays)-1})
    return encoded, arrays


@pytest.mark.parametrize("case", requests.CASES)
def test_v1_v2_full_canonical_tree_parity_and_commit(tmp_path, case):
    request, value = requests.build(case), codec_result(case)
    first = codec.write(tmp_path/"v1", value, case=case, request=request, proof_kind="synthetic_test")
    second = codec_v2.write(tmp_path/"v2", value, case=case, request=request)
    assert canonical(first.result) == canonical(second.result)
    assert (tmp_path/"v2"/packets.COMMIT).is_file()
    assert len(second.manifest["arrays"]) == len(first.manifest["arrays"])+20
    with pytest.raises(ValueError, match="tree codec"):
        packets.read_packet(tmp_path/"v2", manifest_sha256=second.manifest_sha256)


@pytest.mark.parametrize("value", (-(2**127), -(2**63)-1, -1, 0, 2**64-1, 2**100, 2**127-1))
def test_exact_wide_integer_domain_and_independent_decode(value):
    row = frontier("G01")
    row.known_balances[0][2][0] = value
    encoded, arrays = direct([row])
    restored = FrontierColumnsV2().decode(encoded, lambda ref: arrays[ref["$array"]])
    assert type(restored[0].known_balances[0][2][0]) is int
    assert restored[0].known_balances[0][2][0] == value
    restored[0].known_balances[0][2][0] = 123
    assert row.known_balances[0][2][0] == value


@pytest.mark.parametrize("field,value", (("phase", "unicode-\u03bb"), ("report_id", None),
    ("balances", []), ("known_positions", []), ("microstep", 0)))
def test_scalar_null_empty_unicode_are_not_conflated(field, value):
    row = frontier("G01")
    setattr(row, field, value)
    encoded, arrays = direct([row])
    restored = FrontierColumnsV2().decode(encoded, lambda ref: arrays[ref["$array"]])
    assert canonical(restored) == canonical([row])


@pytest.mark.parametrize("field", FIELDS)
def test_missing_getter_is_rejected(field):
    row = frontier("G01")
    delattr(row, field)
    with pytest.raises(ValueError, match="field roster"):
        direct([row])


@pytest.mark.parametrize("value", (2**127, -(2**127)-1, 1.5, np.int64(1), {"unregistered": 1}))
def test_no_cast_or_unknown_scalar_acceptance(value):
    row = frontier("G01")
    row.at = value
    with pytest.raises(ValueError, match="domain|unsupported"):
        direct([row])


@pytest.mark.parametrize("field,value", (("fingerprint", "changed"), ("fields", []), ("rows", True),
    ("columns", []), ("schema", "old")))
def test_encoded_metadata_cannot_silently_change(field, value):
    encoded, arrays = direct([frontier("G01")])
    changed = deepcopy(encoded)
    changed[TAG][field] = value
    with pytest.raises(ValueError, match="identity|cardinality"):
        FrontierColumnsV2().decode(changed, lambda ref: arrays[ref["$array"]])


def test_unreferenced_text_dictionary_and_wrong_dtype_fail():
    encoded, arrays = direct([frontier("G01")])
    refs = encoded[TAG]
    index = refs["strings"]["$array"]
    strings = json.loads(arrays[index].tobytes())+["orphan"]
    arrays[index] = np.frombuffer(json.dumps(strings).encode(), dtype="uint8")
    with pytest.raises(ValueError, match="orphan"):
        FrontierColumnsV2().decode(encoded, lambda ref: arrays[ref["$array"]])
    arrays[index] = arrays[index].astype("int64")
    arrays[index].flags.writeable = False
    with pytest.raises(ValueError, match="dtype"):
        FrontierColumnsV2().decode(encoded, lambda ref: arrays[ref["$array"]])


def test_hash_commit_and_request_binding_are_still_required(tmp_path):
    request = requests.build("G01")
    packet = codec_v2.write(tmp_path/"v2", codec_result(), case="G01", request=request)
    with pytest.raises(ValueError, match="binding"):
        codec_v2.read(tmp_path/"v2", manifest_sha256=packet.manifest_sha256,
            case="G01", request=requests.build("G01", variant="future"))
    (tmp_path/"v2"/packets.COMMIT).unlink()
    with pytest.raises(ValueError, match="missing"):
        codec_v2.read(tmp_path/"v2", manifest_sha256=packet.manifest_sha256, case="G01", request=request)

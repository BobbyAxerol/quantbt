"""Cold diagnostic boundaries, not an account or qualified timing study."""
import numpy as np
import pytest

from tools.q121_runtime.mode1_helpers167 import definitions, array_digest, cell_key, HELPERS, SIZES


def test_ast_extracts_only_exact_named_definitions_without_top_level_effects():
    text = "raise RuntimeError('must not execute')\ndef allowed(): return 7\ndef forbidden(): raise ValueError()\n"
    value = definitions(text, {"allowed"}, "_mode1_helper_test")
    assert value["allowed"]() == 7 and "forbidden" not in value


@pytest.mark.parametrize("source", ["def other(): pass", "def allowed(): pass\ndef allowed(): pass", "allowed=7"])
def test_missing_or_duplicate_helpers_are_rejected(source):
    with pytest.raises(ValueError, match="exact named"):
        definitions(source, {"allowed"}, "_mode1_bad_helper")


def test_array_identity_includes_type_shape_and_values():
    original = np.arange(8, dtype=np.int64)
    assert array_digest(original) == array_digest(original.copy())
    assert array_digest(original) != array_digest(original.reshape(2, 4))
    assert array_digest(original) != array_digest(original.astype(np.float64))
    changed = original.copy(); changed[-1] = 0
    assert array_digest(original) != array_digest(changed)


def test_registered_cells_have_distinct_create_only_progress_paths():
    keys = [cell_key(helper, size) for size in SIZES for helper in HELPERS]
    assert len(keys) == len(set(keys)) == 8


@pytest.mark.parametrize("helper,size", [("unknown",4096),("prepare_funding",True),("_readonly",1)])
def test_unregistered_cell_cannot_get_a_receipt_identity(helper,size):
    with pytest.raises(ValueError): cell_key(helper,size)

"""A multiplier vector on a recorded outcome travels with its identity."""

from dataclasses import replace
import math

import pytest

from quantbt.core.outcome_source import ExecutedOutcomeSourceV1, OutcomeInvalid
from .test_executed_position_outcomes import partial


@pytest.mark.parametrize(
    "replacement",
    [[], [1.0, 2.0], [False], [1], [0.0], [-1.0], [math.nan], [math.inf], [1.1], None],
)
def test_multiplier_edit_is_not_an_old_archive(replacement):
    original = partial().metadata["executed_outcome_source_v1"]
    assert "linear_contract_sizes" not in original.to_metadata()
    bound = replace(original, linear_contract_sizes=(1.0,))
    assert bound.result_identity != original.result_identity
    metadata = bound.to_metadata()
    assert ExecutedOutcomeSourceV1.from_metadata(metadata) == bound
    if replacement is None:
        del metadata["linear_contract_sizes"]
    else:
        metadata["linear_contract_sizes"] = replacement
    with pytest.raises(OutcomeInvalid):
        ExecutedOutcomeSourceV1.from_metadata(metadata)

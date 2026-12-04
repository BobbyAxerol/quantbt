"""A native zero storage slot is not a closed trade or missing inventory."""
import pytest
from quantbt.core.financial_revision_source import _terminal_matches_revision


def test_busted_native_zero_slot_preserves_the_empty_episode_population():
    assert _terminal_matches_revision((),((7,2,0,0),),{(7,2)})
    assert _terminal_matches_revision(((7,1,0,20),),((7,1,0,20),(7,2,0,0)),{(7,2)})


@pytest.mark.parametrize('projected,observed,void_keys',[
    ((),((7,2,1,0),),{(7,2)}),
    ((),((7,2,0,1),),{(7,2)}),
    ((),((7,2,0,0),),set()),
    ((),((7,3,0,0),),{(7,2)}),
    (((7,1,0,20),),(),{(7,1)}),
    (((7,1,0,20),),((7,1,0,21),),{(7,1)}),
    (((7,1,2,0),),((7,1,1,0),),{(7,1)}),
    (((7,1,0,20),),((7,1,0,20),(7,2,0,1)),{(7,2)}),
])
def test_zero_slot_exception_cannot_hide_missing_lots_realization_or_foreign_keys(projected,observed,void_keys):
    assert not _terminal_matches_revision(projected,observed,void_keys)

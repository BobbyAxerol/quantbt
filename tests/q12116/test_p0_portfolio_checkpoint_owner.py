"""A restore must agree with both the envelope and the recorded portfolio owner."""

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio._binding import bind_portfolio
from quantbt.alpha_portfolio._session import AccountSession
from quantbt.contracts._shared import ContractError
from tests.test_mac_p09_session import CHECKPOINT_AT, _step, configuration, strategy


@pytest.mark.parametrize("after_orders", [False, True])
def test_relabelled_checkpoint_does_not_transfer_pending_decision(after_orders):
    inputs = configuration()
    original = bind_portfolio(*inputs, seed=7)
    other = bind_portfolio(*inputs, seed=8)
    manifest = original.manifest
    assert replace(manifest, seed=8) == other.manifest
    assert replace(manifest, native_elf_sha256="0" * 64).run_sha256 != manifest.run_sha256

    actor = strategy()
    with AccountSession(original) as session:
        pending = session.advance()
        if after_orders:
            while pending.received_at != CHECKPOINT_AT:
                _step(session, pending, actor)
                pending = session.advance()
        checkpoint = session.checkpoint(b"owner-7")

    with pytest.raises(ContractError, match="checkpoint must bind the resolved run"):
        AccountSession.restore(other, checkpoint)
    # A caller copying the target run ID onto the envelope must still fail.
    relabelled = replace(checkpoint, run_sha256=other.manifest.run_sha256)
    with pytest.raises(ContractError, match="invalid ownership state for this run"):
        AccountSession.restore(other, relabelled)

    restored, state = AccountSession.restore(original, checkpoint)
    with restored:
        assert restored.pending.received_at == pending.received_at
        assert state == b"owner-7"

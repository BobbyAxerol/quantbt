"""A sealed model may be reused without another fit or new wall-generation ID."""
from tests.q12116 import activation_handoff_fixtures as fixtures
from tests.q12116.test_activation_public import plan

def test_supplied_handoffs_do_not_refit_or_change_model_identity(monkeypatch):
    initial,pending=fixtures.handoffs()
    def denied(*args,**kwargs):raise AssertionError('sealed handoff reuse must not fit again')
    monkeypatch.setattr(fixtures,'handoffs',denied)
    row=plan('base',handoffs_override=(initial,pending))
    activation=row['window'].callback_activation
    assert activation.initial is initial and activation.pending[0] is pending
    assert activation.pending[0].model.model_id==pending.model.model_id
    assert not row['created'] and not row['tape']

def test_unbound_default_has_no_model_fixture_dependency(monkeypatch):
    def denied(*args,**kwargs):raise AssertionError('unbound baseline has no model to fit')
    monkeypatch.setattr(fixtures,'handoffs',denied)
    row=plan('unbound-default')
    assert row['window'].callback_activation is None and len(row['window'].parts)==2
    assert not row['tape']

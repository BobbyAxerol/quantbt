"""Exact public/native witnesses; no alpha study or built-in schedule claim."""
import numpy as np

from tests.q12116 import final_causal_fixtures as fixture


def without_namespace(rows):
    return [{key: value for key, value in row.items() if key != 'namespace'} for row in rows]


def test_callback_owned_refit_has_no_fold_end_or_namespace_market_trigger():
    results = {name: fixture.execute_refit(fixture.refit_plan(name)) for name in fixture.REFIT_CASES}
    first, future, renamed = (results[name] for name in fixture.REFIT_CASES)
    assert len(first[1]['fits']) >= 2
    assert [row['bar'] for row in first[1]['fits']] == [row['bar'] for row in renamed[1]['fits']]
    assert without_namespace(first[1]['fits']) == without_namespace(renamed[1]['fits'])
    assert without_namespace(first[1]['decisions']) == without_namespace(renamed[1]['decisions'])
    for field in ('equity', 'positions', 'fees', 'funding', 'margin'):
        np.testing.assert_array_equal(getattr(first[0], field), getattr(renamed[0], field))
        np.testing.assert_array_equal(getattr(first[0], field).iloc[:12], getattr(future[0], field).iloc[:12])
    for kind in ('fits', 'decisions'):
        prefix = lambda value: [row for row in value[1][kind] if row['bar'] < 12]
        assert prefix(first) == prefix(future)
    assert first[1]['observed_prices'][12:] != future[1]['observed_prices'][12:]
    for _, facts in results.values():
        for fit in facts['fits']:
            assert fit['sample_end_bar'] == fit['bar'] and fit['sample_start_bar'] == fit['bar'] - 3
            assert fit['values'] == facts['observed_prices'][fit['bar'] - 3:fit['bar'] + 1]
            assert fit['mean'] == sum(fit['values']) / 4
            assert fit['scale'] == max(float(np.std(fit['values'], ddof=0)), .5)


def test_seeded_execution_stream_survives_unseen_suffix_and_interleaved_continuation():
    from tests.algorithms_q12110.test_q12110_public import commands, fills
    from quantbt.backends.financial_replay_adapter import adapt_native_financial_result

    class DefaultCapture:
        def start(self, plan): pass
        def complete(self, name, output, facts): pass
        def observation(self, name, observation): pass
        def pause(self, name, facts): pass
        def failure(self, error, attempts): pass

    plans = [fixture.rng_plan(name) for name in fixture.RNG_CASES]
    raw = fixture.run_rng_owners(plans, DefaultCapture())
    outputs = {name: adapt_native_financial_result(next(row['request'] for row in plans if row['name'] == name), value)
               for name, value in raw.items()}
    # Actual commands and reports carry event IDs, not just a shared global seed.
    assert commands(outputs['G1']) == commands(outputs['G3'])
    assert fills(outputs['G1']) == fills(outputs['G3'])
    prefix = lambda name: [row for row in commands(outputs[name]) if row['requested_at'] < 30]
    assert prefix('G1') == prefix('G2')
    assert sum(row['fill_delta_lots'] for row in fills(outputs['G1'])) == 31
    assert outputs['G1'].nav == outputs['G3'].nav == 20000
    assert commands(outputs['G1']) != commands(outputs['G4'])
    for name in ('G1', 'G3', 'G4'):
        seed = next(row['seed'] for row in plans if row['name'] == name)
        remaining = 31
        for row in commands(outputs[name]):
            if row['command_kind'] != 0:
                continue
            seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
            expected = min(1 + seed % 5, remaining)
            assert row['demand_count'] == expected
            remaining -= expected
        assert remaining == 0

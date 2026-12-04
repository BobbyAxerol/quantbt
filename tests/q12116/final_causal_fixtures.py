"""Bounded caller-owned adaptive refits and local native RNG continuity."""
import numpy as np
import pandas as pd

from quantbt import OrderSide, QuantBTEndpoint, StrategyContextRequirements

REFIT_CASES = ('R1', 'R2', 'R3')
RNG_CASES = ('G1', 'G2', 'G3', 'G4')


def refit_plan(name):
    if name not in REFIT_CASES:
        raise ValueError('unknown registered refit case')
    close = np.asarray([100, 101, 100, 101, 103, 105, 104, 110, 111, 109,
                        110, 112, 111, 114, 115, 113, 117, 118, 116, 120], dtype=float)
    if name == 'R2':
        close[12:] += np.arange(1, 9) * 3
    index = pd.date_range('2024-01-01', periods=len(close), freq='h', tz='UTC')
    frame = pd.DataFrame(dict(open=close, high=close + 1, low=close - 1,
                              close=close, volume=1000.), index=index)
    return dict(name=name, data=frame, namespace_change_bar=7 if name == 'R3' else None,
                endpoint=dict(initial_capital=1000., leverage=1., fee_rate=.001,
                    use_funding=False, native_backend='rust', report_level='audit',
                    reactive_runtime='numeric_every_bar_v1', reactive_kernel_mode='single_pass',
                    execution_contract='event_lifecycle_v2_next_bar_close'))


class CausalRefitPolicy:
    quantbt_reactive_numeric_v1 = True
    quantbt_requirements = StrategyContextRequirements(market=('close',), account=('equity',),
        positions=('qty',), fills='new_only', events='new_only', active_orders='none', context_mode='numeric')

    def __init__(self, namespace_change_bar):
        self.namespace_change_bar = namespace_change_bar
        self.namespace = 'initial'
        self.prices, self.fits, self.decisions = [], [], []
        self.last_fit_bar = None
        self.mean = self.scale = None

    def on_bar_close(self, context, out):
        bar, close = int(context.bar_index), float(context.close(0))
        self.prices.append(close)
        if bar == self.namespace_change_bar:
            self.namespace = 'renamed-only'
        trigger = len(self.prices) >= 4 and (self.last_fit_bar is None or (
            bar - self.last_fit_bar >= 4 and abs(close - self.mean) >= 2 * self.scale))
        if trigger:
            values = np.asarray(self.prices[-4:], dtype=float)
            self.mean = float(values.mean())
            self.scale = max(float(values.std(ddof=0)), .5)
            self.last_fit_bar = bar
            self.fits.append(dict(bar=bar, cutoff_ns=int(context.timestamp_ns),
                sample_start_bar=bar - 3, sample_end_bar=bar, values=values.tolist(),
                mean=self.mean, scale=self.scale, namespace=self.namespace))
        quantity = float(context.position_qty(0))
        target = int(self.mean is not None and close >= self.mean)
        commands = []
        if target and quantity == 0:
            out.market(0, OrderSide.BUY, 1.)
            commands.append(('buy', 1.))
        elif not target and quantity > 0:
            out.market(0, OrderSide.SELL, quantity, reduce_only=True)
            commands.append(('sell', quantity))
        self.decisions.append(dict(bar=bar, timestamp_ns=int(context.timestamp_ns), close=close,
            namespace=self.namespace, fit_count=len(self.fits), target=target, quantity=quantity,
            equity=float(context.equity), commands=commands))


def execute_refit(plan):
    actor = CausalRefitPolicy(plan['namespace_change_bar'])
    endpoint = QuantBTEndpoint.native_event_strategy(**plan['endpoint'])
    result = endpoint.prepare_native_event_strategy(data=plan['data'], symbols=['X']).run(actor)
    return result, dict(fits=actor.fits, decisions=actor.decisions, observed_prices=actor.prices)


def rng_plan(name):
    from tests.algorithms_q12110.test_q12110_public import book, request, task, template
    from quantbt.core.order_algorithms import AlgorithmSlicing
    if name not in RNG_CASES:
        raise ValueError('unknown registered RNG case')
    policy = AlgorithmSlicing(child_count=5, minimum_child_count=1, cadence_ns=7,
                             twap=True, random_seed=19 if name == 'G4' else 731)
    spec = task(policy, place=template(style='market', price_ticks=None, demand_count=31))
    later = 150 if name == 'G2' else 100
    value = request(spec, books=(book(1, 1, asks=((100, 100),)),
        book(2, 40, bids=((later - 1, 100),), asks=((later, 100),))),
        decisions=(10, 20, 30, 50, 70, 90))
    return dict(name=name, request=value, seed=policy.random_seed)


def run_rng_owners(plans, capture):
    """One existing native owner per case; pause is deliberately in-process."""
    from quantbt.core.financial_replay import native_financial_module
    owners, decisions, outputs = {}, {}, {}
    attempted = []
    try:
        for plan in plans:
            name = plan['name']
            capture.start(plan)
            attempted.append(name)
            owners[name] = native_financial_module(plan['request']).NativeFeedbackSessionCore.from_financial_request(plan['request'])
            decisions[name] = []

        def advance(name):
            observation = owners[name].advance_orders()
            if observation is None:
                output = owners[name].financial_result()
                capture.complete(name, output, dict(decisions=decisions[name], seed=next(
                    row['seed'] for row in plans if row['name'] == name)))
                outputs[name] = output
                return False
            capture.observation(name, observation)
            decisions[name].append(dict(received_at=int(observation.received_at),
                decision_id=int(observation.decision_id), event_id=int(observation.event_id)))
            owners[name].submit_orders(())
            return True

        for name in ('G1', 'G2'):
            while advance(name):
                pass
        paused = advance('G3')
        if not paused:
            raise AssertionError('registered continuation must pause a live owner')
        capture.pause('G3', decisions['G3'][-1])
        live = {'G3', 'G4'}
        while live:
            for name in ('G4', 'G3'):
                if name in live and not advance(name):
                    live.remove(name)
        return outputs
    except BaseException as error:
        capture.failure(error, attempted)
        raise
    finally:
        for owner in owners.values():
            owner.close()

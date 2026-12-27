"""Finite candle quote preparation and the existing actual Nautilus engine."""
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal
import hashlib,json,math
import numpy as np
import pandas as pd
from ...core.nautilus_candle import plan_vertex_quotes
from ...core.nautilus_liquidity import NautilusCandleExecutionV2,plan_liquid_vertices,validate_partial_command
from ...core.nautilus_liquidity_facts import NautilusLiquidityObserverV1
from ...core.orders import OrderCommand,OrderIntent,OrderAction,order_intents_to_lifecycle_commands
from ...core.schema import OrderSide,OrderType,TimeInForce
from ...core.strategy_inventory import StrategyInventoryBook
from ...core.results import BacktestResultV2
from ...core.bar_outcome_journal import BarOutcomeJournalV1
from ...core.bar_outcome_source import bind_bar_outcome_source
from ...core.native_money import NativeCashChangeV1,NativeMoneyObserverV1
from ...core.quantity_request import quantize_requested_quantity_v2,REQUESTED_QUANTITY_RULE_V2
from ._dependency import require_nautilus
from .instruments import make_binance_perpetual
from .execution_facts import NautilusExecutionRecorder,attach_error_prefix,finish_native_engine
from .owned_cycles import NautilusOwnedCycles,number
from .price_grid import bind_vertex_prices

def prepare_commands(orders,index,symbols,instruments,profile):
    rows=tuple(orders)
    if all(isinstance(c,OrderIntent) for c in rows):rows=order_intents_to_lifecycle_commands(rows)
    if any(type(c) is not OrderCommand for c in rows):raise TypeError('native vertex profile requires canonical lifecycle commands')
    if any(c.side is not None and type(c.side) is not OrderSide for c in rows):
        raise TypeError('native vertex commands require canonical OrderSide enum values')
    if len(rows)>1024:raise ValueError('native vertex command forecast exceeds1024')
    if getattr(profile,'stop_market_activation',None)=='persistent_native_market_v1':
        if any(c.order_type is OrderType.STOP_MARKET for c in rows):
            raise NotImplementedError('persistent native market continuation currently requires generated owned GTC stop-loss orders')
        identifiers={c.order_id for c in rows if c.action in (OrderAction.PLACE,OrderAction.REPLACE) and c.order_id}
        if any(c.parent_order_id is not None and c.parent_order_id not in identifiers for c in rows):
            raise NotImplementedError('persistent owned stops cannot be external conditional parents')
    by_bar=defaultdict(list);seen=set();quantized=[];gross={s:0. for s in symbols}
    for i,c in enumerate(rows):
        if c.portfolio_target is not None or c.actual_fill_group is not None:
            raise NotImplementedError('native vertex profile does not erase Python target/exclusive-fill sidecars')
        if c.owned_protection is not None and c.reduce_only:
            raise NotImplementedError('native vertex profile generates its actual-fill brackets; submit owned entries/policy amendments')
        ts=pd.Timestamp(c.timestamp)
        if ts.tz is None:raise ValueError('explicit UTC effective close label required')
        ts=ts.tz_convert('UTC')
        if ts not in index or index.get_loc(ts)==0:raise ValueError('commands require an executable exact close label after the initial snapshot')
        if c.action in (OrderAction.PLACE,OrderAction.REPLACE):
            validate_partial_command(c,profile)
            if c.reduce_only and c.tif is TimeInForce.FOK and c.order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT):
                error = NotImplementedError(
                    'native vertex reduce-only FOK requires MARKET or LIMIT at the submission clock'
                )
                error.quantbt_preflight_refusal_v1 = {
                    'native_owner_started': False, 'reason': 'reduce_only_fok_trigger_authority_required',
                }
                raise error
            if c.symbol not in instruments:raise ValueError('command symbol outside immutable native universe')
            identifier=c.order_id or c.tag or f'nautilus-source-{i}'
            if identifier in seen:raise ValueError('native client IDs must be unique across accepted revisions')
            seen.add(identifier);instrument=instruments[c.symbol];step=number(instrument.size_increment)
            if not math.isfinite(c.qty) or c.qty<=0.:raise ValueError('finite positive native requested quantity required')
            qty=quantize_requested_quantity_v2(c.qty,1.,qty_step=step)
            if qty<number(instrument.min_quantity) or qty>number(instrument.max_quantity):
                raise ValueError('native requested quantity outside instrument lot constraints')
            if c.tif is TimeInForce.GTD:
                if c.order_type is OrderType.MARKET or c.expires_at is None or pd.Timestamp(c.expires_at).value%1000:
                    raise NotImplementedError('native GTD requires non-market order and exact microsecond expiry')
            if c.close_group_on_flat_fill and c.owned_protection is None:
                raise NotImplementedError('native vertex cycle requires an explicit strategy-owned protection policy')
            c=replace(c,order_id=identifier,qty=qty,metadata={**c.metadata,'native_requested_qty':c.qty})
            gross[c.symbol]+=qty*(3. if c.owned_protection is not None else 1.)
        elif c.action is OrderAction.AMEND and c.expires_at is not None:
            raise NotImplementedError('native order expiry cannot be silently changed by AMEND')
        if c.action is OrderAction.AMEND and c.qty is not None:
            if c.symbol not in instruments:raise ValueError('native quantity amendment requires its symbol')
            instrument=instruments[c.symbol];step=number(instrument.size_increment)
            qty=quantize_requested_quantity_v2(c.qty,1.,qty_step=step)
            if qty<number(instrument.min_quantity) or qty>number(instrument.max_quantity):
                raise ValueError('native amended quantity outside instrument lot constraints')
            c=replace(c,qty=qty,metadata={**c.metadata,'native_requested_qty':c.qty})
            gross[c.symbol]+=3*qty
        by_bar[index.get_loc(ts)].append(c);quantized.append(c)
    if type(profile) is not NautilusCandleExecutionV2 and any(q>profile.quote_size for q in gross.values()):
        raise ValueError('full eligible native quote forecast exceeds predeclared size; partial scenario not admitted')
    return tuple(quantized),dict(by_bar)

def run_owned_candle(config,data,orders,symbols,params):
    nt=require_nautilus()
    if nt.version!='1.230.0':
        error=NotImplementedError('native candle profile is qualified only against Nautilus1.230.0')
        error.quantbt_preflight_refusal_v1=dict(native_owner_started=False,contract='nautilus_candle_vertices_v1')
        raise error
    symbols=list(symbols or data);profile=config.execution_profile
    initial_money=nt.Money(config.starting_balance,nt.USDT)
    if initial_money.as_decimal()!=Decimal(str(config.starting_balance)):
        raise ValueError('initial capital must lie on the native account currency lattice')
    currency_precision=int(nt.USDT.precision)
    partial=type(profile) is NautilusCandleExecutionV2
    if partial:index,raw_plan,raw_books=plan_liquid_vertices(data,symbols,profile)
    else:index,raw_plan=plan_vertex_quotes(data,symbols,profile);raw_books=()
    instruments={s:make_binance_perpetual(s,nt) for s in symbols}
    persistent=partial and getattr(profile,'stop_market_activation','guard_unsupported_residual_v1')=='persistent_native_market_v1'
    if persistent and any(number(i.make_price(Decimal(str(profile.price_ceiling))))!=profile.price_ceiling
            or number(i.price_increment)<=0. for i in instruments.values()):
        raise ValueError('persistent native stop envelope must lie on every instrument price lattice')
    ids={s:str(i.id) for s,i in instruments.items()};native_symbols=[ids[s] for s in symbols]
    for instrument in instruments.values():
        if instrument.is_inverse or str(instrument.settlement_currency)!='USDT' or number(instrument.multiplier)!=1.:
            raise NotImplementedError('native vertex journal requires linear multiplier1 USDT settlement')
        if float(instrument.maker_fee)<0. or float(instrument.taker_fee)<0.:
            raise NotImplementedError('native vertex fee-credit authority is not admitted')
    level=config.metadata.get('report_level','audit');details=level!='score'
    plan,books,native_prices,price_grid=bind_vertex_prices(
        raw_plan,raw_books,instruments,policy=profile.price_grid_policy,retain_details=details)
    commands,by_bar=prepare_commands(orders,index,symbols,instruments,profile)
    liquidity=NautilusLiquidityObserverV1(books,ids,{s:number(instruments[s].size_increment) for s in symbols},
        int(index.asi8[-1])) if partial else None
    if any(c.tif is TimeInForce.GTD and pd.Timestamp(c.expires_at).value in {row[0] for row in (*plan,*books)} for c in commands):
        error=NotImplementedError('native GTD deadline coincident with a quote needs pre-market timer authority')
        error.quantbt_preflight_refusal_v1=dict(native_owner_started=False,contract='nautilus_candle_vertices_v1')
        raise error
    from nautilus_trader.accounting.margin_models import LeveragedMarginModel
    from .risk_envelope import financed_envelope
    risk=financed_envelope(config,commands,instruments,plan,LeveragedMarginModel(),nt.PositionSide.LONG)
    for c in commands:
        if c.owned_protection is not None:
            low=min(row[4] for row in plan if row[2]==c.symbol)
            pct=max(x or 0. for x in (c.owned_protection.take_profit_pct,c.owned_protection.stop_loss_pct))
            if low*(1-pct)<=number(instruments[c.symbol].price_increment)/2:
                raise ValueError('protection forecast can round to zero at the instrument tick')
    close_lookup={(b,s):price for _,b,s,phase,price in plan if phase=='CLOSE'}
    close_values=np.array([[close_lookup[(b,s)] for s in symbols] for b in range(len(index))])
    close_frame=pd.DataFrame(close_values,index=index,columns=['Close_'+s for s in native_symbols])
    inventory=StrategyInventoryBook(native_symbols,[1.]*len(symbols),retain_details=details,
        quantity_steps=[number(instruments[s].size_increment) for s in symbols]);inventory.enable()
    engine=nt.BacktestEngine(config=nt.BacktestEngineConfig(trader_id=nt.TraderId(config.trader_id),
        logging=nt.LoggingConfig(log_level=config.log_level,bypass_logging=config.bypass_logging),
        risk_engine=nt.RiskEngineConfig(bypass=config.bypass_risk)))
    strategy=None;primary_error=None;completed_result=None
    try:
        engine.add_venue(venue=nt.BINANCE_VENUE,oms_type=nt.OmsType.NETTING,account_type=nt.AccountType.MARGIN,
            base_currency=nt.USDT,starting_balances=[nt.Money(config.starting_balance,nt.USDT)],
            default_leverage=Decimal(str(config.leverage)),fee_model=nt.MakerTakerFeeModel(),
            bar_execution=False,trade_execution=False,use_message_queue=False,liquidity_consumption=True,
            reject_stop_orders=False,use_reduce_only=False,
            **({'book_type':nt.BookType.L2_MBP} if partial else {}))
        for instrument in instruments.values():engine.add_instrument(instrument)
        from .liquidity_feed import native_feed
        native_feed(engine,nt,instruments,plan,profile,books,native_prices)
        expected={(ts,ids[s]):(bar,s,phase,price) for ts,bar,s,phase,price in plan}
        expected_order={(ts,ids[s]):i for i,(ts,bar,s,phase,price) in enumerate(plan)}
        expected_books={(row[0],ids[row[2]]) for row in books}
        book_lookup={(row[0],ids[row[2]]):row for row in books}
        last_vertex={}
        for ts,bar,s,phase,price in plan:last_vertex[(bar,s,phase.split('_')[0])]=(ts,ids[s])
        final_frontiers=set(last_vertex.values())
        marks=[];closed_symbols=defaultdict(set)
        class OwnedStrategy(nt.Strategy):
            def __init__(self):
                super().__init__(nt.StrategyConfig(strategy_id=config.strategy_id,order_id_tag=config.strategy_id.rsplit('-',1)[-1]))
                self.execution_recorder=NautilusExecutionRecorder(retain_details=details)
                self.money_observer=NativeMoneyObserverV1(native_symbols,
                    [number(instruments[s].size_increment) for s in symbols],currency_precision)
                self.last_native_wallet=None
                self.controller=NautilusOwnedCycles(self,nt,instruments,ids,inventory,
                    stop_price_ceiling=profile.price_ceiling if persistent else None,
                    price_grid_policy=profile.price_grid_policy)
                self.seen_frontiers=set();self.seen_books=set()
            def on_start(self):
                self.last_native_wallet=self.portfolio.account(nt.BINANCE_VENUE).balance_total(nt.USDT).as_decimal()
                for instrument in instruments.values():
                    self.subscribe_quote_ticks(instrument.id)
                    if partial:self.subscribe_order_book_depth(instrument.id,book_type=nt.BookType.L2_MBP,depth=10)
            def on_order_book_depth(self,depth):
                key=(int(depth.ts_event),str(depth.instrument_id))
                if key not in expected_books or key in self.seen_books:
                    raise RuntimeError('native depth snapshot is missing or repeated')
                self.seen_books.add(key)
            def observe_cash_change(self,event):
                after=self.portfolio.account(nt.BINANCE_VENUE).balance_total(nt.USDT).as_decimal()
                witness=NativeCashChangeV1(str(self.last_native_wallet),str(after),
                    str(event.commission.as_decimal()),currency_precision)
                self.last_native_wallet=after
                return witness
            def on_quote_tick(self,tick):
                key=(int(tick.ts_event),str(tick.instrument_id))
                if key not in expected or key in self.seen_frontiers:raise RuntimeError('native quote frontier is missing or repeated')
                if expected_order[key]!=len(self.seen_frontiers):raise RuntimeError('native quote order differs from the sealed frontier sequence')
                self.seen_frontiers.add(key);bar,s,phase,price=expected[key]
                if number(tick.bid_price)!=price or number(tick.ask_price)!=price:raise RuntimeError('native quote price differs from sealed grid')
                self.controller.now_ns=int(tick.ts_event);self.controller.bar=bar
                if phase=='OPEN':
                    for command in by_bar.get(bar,()):
                        if command.symbol==s or command.symbol is None and s==symbols[0]:self.controller.apply(command)
                if persistent:
                    self.controller.latch_stops(s,price)
                    self.controller.continue_stops(s,(bar,phase.split('_')[0]),liquidity)
                if key in final_frontiers:self.controller.assert_vertex_settled(s,price,liquidity)
                if phase=='CLOSE':
                    closed_symbols[bar].add(s)
                    if len(closed_symbols[bar])==len(symbols):self.mark(bar)
            def mark(self,bar):
                quantities=[];unrealized=0.;unrealized_by_symbol=[]
                for j,s in enumerate(symbols):
                    positions=self.cache.positions_open(instrument_id=instruments[s].id)
                    qty=sum(number(p.quantity)*(1. if p.side==nt.PositionSide.LONG else -1.) for p in positions)
                    quantities.append(qty)
                    price = native_prices[s, close_values[bar, j]]
                    amount=sum(number(p.unrealized_pnl(price)) for p in positions)
                    unrealized_by_symbol.append(amount);unrealized+=amount
                money=self.portfolio.account(nt.BINANCE_VENUE).balance_total(nt.USDT)
                wallet=number(money);nav=wallet+unrealized
                if not math.isfinite(nav) or nav<0.:raise RuntimeError('native owner NAV is outside admitted non-liquidation profile')
                self.money_observer.mark(prices=close_values[bar],native_unrealized=unrealized_by_symbol,inventory=inventory)
                inventory.snapshot(prices=close_values[bar],account_positions=quantities,account_pnl=nav-config.starting_balance,
                    include_details=False,include_marks=False)
                inventory.record(bar=bar,prices=close_values[bar],account_positions=quantities,account_pnl=nav-config.starting_balance)
                marks.append((bar,wallet,unrealized,nav,tuple(quantities),tuple(map(float,close_values[bar])),
                    tuple(unrealized_by_symbol),str(money.as_decimal())))
            def current_quote(self,symbol):
                row=expected.get((self.controller.now_ns,ids[symbol]))
                if row is not None:return row[3]
                book=book_lookup.get((self.controller.now_ns,ids[symbol]))
                if book is not None:return book[4]
                tick=self.cache.quote_tick(instruments[symbol].id)
                if tick is None:raise RuntimeError('native protection has no observed quote frontier')
                return (number(tick.bid_price)+number(tick.ask_price))/2.
            def native_event(self,method,event):
                self.controller.now_ns=int(event.ts_event)
                self.controller.bar=int(np.searchsorted(index.asi8,int(event.ts_event),side='left'))
                if self.controller.bar>=len(index):raise RuntimeError('native action settled outside the admitted account calendar')
                return getattr(self.controller,method)(event)
            def gtd_deadline(self,native_id,event):
                self.controller.now_ns=int(event.ts_event)
                self.controller.bar=int(np.searchsorted(index.asi8,int(event.ts_event),side='left'))
                state=self.controller.native_states[native_id]
                if self.controller.live(state):
                    self.controller.cancel(state)
                    self.controller.event(state.command,'gtd_deadline','GTD_CANCEL_ACK',actual_timestamp_ns=int(event.ts_event))
            def on_order_filled(self,event):
                self.native_event('filled',event)
                if liquidity is not None:liquidity.consume(instrument_id=str(event.instrument_id),timestamp_ns=int(event.ts_event),
                    signed_quantity=event.last_qty.as_decimal()*(1 if event.order_side==nt.OrderSide.BUY else -1))
            def on_order_accepted(self,event):self.native_event('accepted',event)
            def on_order_canceled(self,event):self.native_event('canceled',event)
            def on_order_rejected(self,event):self.native_event('rejected',event)
            def on_order_denied(self,event):self.native_event('rejected',event)
            def on_order_expired(self,event):self.native_event('expired',event)
            def on_order_updated(self,event):self.native_event('updated',event)
            def on_order_triggered(self,event):self.native_event('triggered',event)
            def on_order_cancel_rejected(self,event):raise RuntimeError('native cancel rejected: '+str(event.reason))
            def on_order_modify_rejected(self,event):raise RuntimeError('native modification rejected: '+str(event.reason))
            def on_stop(self):
                self.controller.ending=True
                for state in tuple(self.controller.states):
                    if self.controller.live(state):self.controller.cancel(state)
        strategy=OwnedStrategy();engine.add_strategy(strategy);engine.run()
        if len(strategy.seen_frontiers)!=len(plan) or [r[0] for r in marks]!=list(range(len(index))):
            raise RuntimeError('native engine did not commit every planned frontier/close mark')
        controller=strategy.controller
        if partial and (len(strategy.seen_books)!=len(books) or liquidity.fill_count!=strategy.execution_recorder.total_count):
            raise RuntimeError('native book/fill observation population is incomplete')
        if any(controller.live(state) for state in controller.states):raise RuntimeError('native order cleanup left active submitted/deferred state')
        if any(v!='ACK_CANCELED' for v in controller.cancel_requests.values()):raise RuntimeError('native terminal cancellation is incomplete')
        facts=strategy.execution_recorder.freeze()
        price_grid["projected_command_count"] = sum(row["kind"] == "price_projection" for row in controller.events)
        equity=pd.Series([r[3] for r in marks],index=index,name='equity')
        positions=pd.DataFrame([r[4] for r in marks],index=index,columns=['Position_'+s for s in native_symbols])
        fills=facts.fills(index,native_symbols) if details else []
        fees=pd.Series([controller.fees_by_bar.get(b,0.) for b in range(len(index))],index=index,name='fees')
        source=dict(profile=profile.to_metadata(),native_engine_version=nt.version,requested_quantity_rule=REQUESTED_QUANTITY_RULE_V2,
            native_fees={ids[s]:dict(maker=float(instruments[s].maker_fee),taker=float(instruments[s].taker_fee)) for s in symbols},
            native_quantity_steps=tuple(number(instruments[s].size_increment) for s in symbols),
            native_money_precision=currency_precision,native_cash_witness='actual_wallet_delta_per_execution_v1',
            risk_envelope=risk,price_grid=price_grid,
            encoded_quote_plan_sha256=hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest(),symbol_aliases=ids)
        if partial:source['native_liquidity_v1']=liquidity.proof()
        metadata=dict(backend='nautilus',engine='nautilus_owned_candle',primary_engine_runs=1,oracle_engine_runs=0,
            fee_rate=None,canonical_one_way_fee_rate=None,fee_round_trip=None,maintenance_ratio=None,
            slippage=0.,slippage_bps=0.,use_funding=False,margin_model='native_instrument_margin',
            report_level=level,execution_contract_id='nautilus_candle_liquidity_v2' if partial else 'nautilus_candle_vertices_v1',native_account_currency='USDT',
            nautilus_candle_execution_v1=source,nautilus_native_account_marks_v1=tuple(marks),
            nautilus_execution_facts_v1=facts if details else None,observed_total_fill_count=strategy.execution_recorder.total_count,
            fills_count=strategy.execution_recorder.total_count,orders_count=len(controller.native_states),
            strategy_inventory_v1=inventory.snapshot(prices=close_values[-1],account_positions=marks[-1][4],account_pnl=equity.iloc[-1]-config.starting_balance),
            owned_cycle_lifecycle_v1=dict(closed_groups=sorted(controller.closed_groups),
                cancel_requests=dict(controller.cancel_requests),cancel_acknowledgments=tuple(controller.cancel_acks),
                modify_acknowledgments=tuple(controller.modify_acks),events=tuple(controller.events) if details else (),
                end_policy='native_cancel_ack_orders_keep_open_inventory'),
            order_commands=commands if details else (),**(params or {}))
        if partial:metadata['nautilus_candle_execution_v2']=metadata.pop('nautilus_candle_execution_v1')
        if persistent:
            metadata['owned_cycle_lifecycle_v1']['stop_market_intents']=tuple(dict(
                original_order_id=s.command.order_id,original_trigger=s.command.trigger_price,
                strategy_id=s.command.strategy_id,symbol=s.command.symbol,pending=s.stop_market_pending,
                cancel_ack=s.stop_latch_acknowledged,
                child_order_ids=tuple(row[0] for row in s.market_children),
                native_child_order_ids=tuple(row[1] for row in s.market_children))
                for s in controller.states if s.stop_latched)
        if details:
            metadata.update(account_report=engine.trader.generate_account_report(nt.BINANCE_VENUE),
                orders_report=engine.trader.generate_orders_report(),positions_report=engine.trader.generate_positions_report(),
                fills_report=engine.trader.generate_order_fills_report())
        result=BacktestResultV2(equity=equity,returns=equity.pct_change().fillna(0.),positions=positions,closes=close_frame,
            symbols=native_symbols,initial_capital=config.starting_balance,leverage=config.leverage,
            fills=fills,fees=fees,funding=pd.Series(0.,index=index),metadata=metadata)
        if level=='audit':
            journal=BarOutcomeJournalV1(native_symbols,[1.]*len(symbols),quantity_steps=source['native_quantity_steps'])
            for fill,fact in zip(fills,facts.rows):
                b=index.get_loc(fill.timestamp);col=native_symbols.index(fill.symbol)
                journal.fill(bar=b,symbol=col,before=journal.positions[col],quantity=fill.signed_qty,price=fill.price,fee=fill.fee,
                    recorded_gross=float(fact.cash_change.realized_gross),recorded_money_precision=currency_precision)
            bind_bar_outcome_source(result,journal=journal,family='event',backend='nautilus',currency='USDT',policy=source,
                observed_terminal_unrealized=marks[-1][6])
        completed_result=result
        return result
    except BaseException as error:
        primary_error=error
        attach_error_prefix(error,engine,strategy,nt.BINANCE_VENUE)
        if liquidity is not None:error.quantbt_nautilus_partial['native_liquidity_v1']=liquidity.proof()
        if strategy is not None:
            error.quantbt_nautilus_partial.update(native_account_marks=tuple(marks),
                lifecycle_events=tuple(strategy.controller.events),cancel_requests=dict(strategy.controller.cancel_requests),
                inventory_observer=inventory)
        raise
    finally:
        finish_native_engine(engine,primary_error=primary_error,completed_result=completed_result)

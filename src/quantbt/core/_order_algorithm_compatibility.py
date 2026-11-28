"""Cold cross-contract guards; never derive fees or eligible inventory here."""
from ..contracts.numeric import validate_rate


def validate_algorithm_combinations(bundle):
    from .order_algorithms import ActualFillBracket, AlgorithmBracket, AlgorithmBracketV2, AlgorithmTrailing
    if bundle.algorithm_bundle is None:
        return
    for task in bundle.algorithm_bundle.tasks:
        if type(task.policy) not in (AlgorithmBracket, AlgorithmBracketV2, AlgorithmTrailing, ActualFillBracket):
            continue
        if (type(task.policy) in (AlgorithmBracket, AlgorithmBracketV2, ActualFillBracket)
                and len(task.policy.take_profits) + 2 > bundle.profile.maximum_commands_per_callback):
            raise ValueError("split protection exceeds command batch capacity; configure a larger explicit profile")
        bindings = [row for row in bundle.instruments if row.symbol == task.template.symbol]
        bindings.extend(event.binding for event in bundle.definition_events if event.binding.symbol == task.template.symbol)
        for binding in bindings:
            if binding.kind != "spot":
                continue
            if task.template.side != 1:
                raise ValueError("spot protection is long-only; use a position instrument for short protection")
            fees = list(binding.maker_fees + binding.taker_fees)
            for profile in bundle.fee_profiles:
                if profile.account != task.template.account or profile.currency != binding.quote:
                    continue
                for schedule in profile.schedules:
                    for tier in schedule.tiers:
                        fees.extend(tier.maker_fees or ())
                        fees.extend(tier.taker_fees or ())
            if any(fee.currency == binding.base and (fee.minimum_count != 0 or
                    validate_rate(fee.rate.strip().replace("_", ""), allow_negative=True) != 0) for fee in fees):
                raise ValueError("spot protection with base-denominated fees requires a net-acquired protection contract; unsupported in algorithm v1")

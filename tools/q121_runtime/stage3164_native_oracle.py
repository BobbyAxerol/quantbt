"""Bounded Stage3 accounting routing and behavior gate; never finance execution."""


def audit(result,request,family):
    if family=='calendar_spread':
        from .stage3164_calendar_actual import audit as selected
    elif family=='portfolio':
        from .stage3164_shared_actual import audit as selected
    else:raise ValueError('registered Stage3 family required')
    return selected(result,request)


def require_behavior(oracle,pilot):
    if oracle['observations_checked']<2:raise ValueError('no complete financial history')
    if pilot.family=='calendar_spread':
        if oracle['original_fills']<(4 if pilot.scenario=='base' else 3):
            raise ValueError('calendar actual entry/hedge/unwind not exercised')
        positions=oracle['terminal_position_lots']
        if pilot.scenario=='base' and any(positions):raise ValueError('base calendar unwind not complete')
        if pilot.scenario=='adverse' and not any(positions):raise ValueError('adverse residual disappeared')
    else:
        if oracle['original_fills']<(4 if pilot.scenario=='base' else 3):
            raise ValueError('shared actual entry/exit/cancel-race not exercised')
        if oracle['principal_count']!=50_000_000_000 or oracle['interest_count']<=0:
            raise ValueError('existing principal/interest not preserved')
    return True

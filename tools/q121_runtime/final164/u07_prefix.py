"""Narrow fixture successor: omit a package that starts after prefix end."""
from dataclasses import replace


def unavailable_prefix(request):
    bundle=request.order_bundle
    package=bundle.package_bundle
    if request.as_of != 1 or len(package.plans) != 1 or package.plans[0].starts_at != 2:
        raise ValueError("only the unavailable U07 prefix fixture is admitted")
    if package.quotes or package.hedge_updates or any(
            e.available_at <= request.as_of for e in package.risk_updates):
        raise ValueError("package contains facts active inside the prefix")
    successor=replace(request,order_bundle=replace(bundle,package_bundle=None))
    restored=replace(successor,order_bundle=replace(successor.order_bundle,package_bundle=package))
    if restored != request:
        raise ValueError("prefix successor changed economics or clocks")
    return successor

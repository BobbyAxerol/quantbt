"""Eligibility only; never resolve Close-All quantity from requested/known lots."""
from ..contracts.numeric import DecimalQuantumV1
from .order_close_all import ExecutionAlgorithmBundleV2
from .order_execution import OrderExecutionBundle


def validate_bundle(bundle):
    algorithms = bundle.algorithm_bundle
    if type(algorithms) is not ExecutionAlgorithmBundleV2:
        return
    algorithms.__post_init__()
    if type(bundle) is not OrderExecutionBundle:
        raise TypeError("close-all requires exact ordinary order bundle")
    if (bundle.recorded_reports or bundle.package_bundle is not None or bundle.business_response_plan is not None
            or bundle.definition_events or bundle.fee_profiles):
        raise NotImplementedError("close-all cannot mix recorded/package/business/definition/fee controllers")
    instruments = {i.symbol: i for i in bundle.instruments}
    for task in algorithms.close_all_tasks:
        instrument = instruments.get(task.symbol)
        if (instrument is None or instrument.kind != "position" or instrument.instrument != task.instrument
                or instrument.definition_revision != task.mandate.definition_revision):
            raise ValueError("close-all requires exact bound position/definition")
        if task.profile_revision != bundle.profile.revision or task.starts_at < bundle.started_at:
            raise ValueError("close-all profile/setup frontier mismatch")
        arm = task.submit_at+bundle.profile.submit_latency_ns
        if arm > (1 << 63)-1 or arm >= task.deadline_at:
            raise ValueError("native arm must precede deadline without overflow")
        for row in bundle.scheduled_commands:
            command = row.command
            if (task.command_id_base <= command.command_id <= task.command_id_base+1
                    or command.order_id == task.order_id
                    or command.action == "place" and command.task_id == task.task_id):
                raise ValueError("external command overlaps close-all reserved IDs")


def validate_request(request):
    validate_bundle(request.order_bundle)
    orders = request.order_bundle
    if request.admission != "model_proposal":
        raise ValueError("close-all requires explicit model_proposal admission")
    if request.product_bundle is not None or request.carry_bundle is not None:
        raise NotImplementedError("close-all does not admit external carry/product position mutation")
    if request.operations:
        raise NotImplementedError("close-all requires order-owned operations")
    for task in orders.algorithm_bundle.close_all_tasks:
        if task.account not in request.accounts or not 0 <= task.instrument < len(request.instruments):
            raise ValueError("close-all account/instrument outside financial plan")
        instrument = request.instruments[task.instrument]
        if instrument.product != "linear" or instrument.price_domain != "positive":
            raise NotImplementedError("close-all requires positive linear positions")
        binding = next(b for b in orders.instruments if b.symbol == task.symbol)
        if DecimalQuantumV1(instrument.quantity_quantum).step != DecimalQuantumV1(binding.quantity_quantum).step:
            raise ValueError("close-all native financial/order quantity grids differ")
        if task.starts_at > request.as_of:
            raise ValueError("close-all start outside financial horizon")

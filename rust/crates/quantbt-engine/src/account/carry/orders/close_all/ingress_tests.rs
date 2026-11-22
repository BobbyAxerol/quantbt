use super::*;
use crate::orders::lifecycle_v1::*;

#[test]
fn external_fills_settlements_and_nested_corrections_reject_before_account_construction() {
    let fill = operation(
        20,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: I,
            lots: -5,
            price: "100".parse().unwrap(),
        },
    );
    let correction = operation(
        21,
        FinancialOperationKindV1::Correction {
            target: 19,
            replacement: Box::new(fill.clone()),
        },
    );
    let nested = operation(
        22,
        FinancialOperationKindV1::Correction {
            target: 18,
            replacement: Box::new(correction.clone()),
        },
    );
    let settlement = operation(
        23,
        FinancialOperationKindV1::PositionSettlement {
            account: A,
            instrument: I,
            price: "100".parse().unwrap(),
            payout: ResourceAmountV1 {
                currency: C,
                count: 0,
            },
            close: true,
            pending: false,
        },
    );
    for op in [fill, correction, nested, settlement] {
        let mut req = request(5, FinancialRetentionV1::Audit);
        req.operations.push(op);
        assert!(validate_ingress(&req, &bundle(vec![])).is_err());
        assert!(CarrySessionV1::new(req, bundle(vec![])).is_err());
    }
}

#[test]
fn embedded_financial_recorded_product_and_nonorder_authorities_reject_at_ingress() {
    let recorded = OrderActionV1::ObservedReport {
        report: ExecutionReportV1 {
            order: OrderIdV1(30),
            id: ReportIdV1(1),
            revision: ReportRevisionV1(0),
            order_revision: OrderRevisionIdV1(1),
            times: times(10),
            economic_ordinal: Some(EconomicOrdinalV1(1)),
            value: ExecutionValueV1::Incremental {
                fill: FillIdV1(1),
                quantity: 5,
                price_count: 100,
            },
        },
        admission: ReportAdmissionV1::Original,
        operation: Some(operation(
            20,
            FinancialOperationKindV1::PositionFill {
                account: A,
                instrument: I,
                lots: -5,
                price: "100".parse().unwrap(),
            },
        )),
    };
    let embedded = OrderActionV1::PackageFinancial {
        package_id: 1,
        node_id: 1,
        action: Box::new(CarryActionV1::Product(
            crate::account::products::ProductActionV1::Terminate {
                account: A,
                instrument: I,
                fixing: 9,
                pending: false,
            },
        )),
        fees: vec![],
    };
    for action in [
        recorded,
        embedded,
        OrderActionV1::ConfigureAlgorithms(vec![]),
        OrderActionV1::ConfigurePackages(vec![]),
        OrderActionV1::CloseAllWake { policy_id: 7 },
        OrderActionV1::CommandArrival(place(30, -1, 5, OrderTimeInForceV1::Ioc)),
    ] {
        assert!(
            validate_ingress(
                &request(5, FinancialRetentionV1::Audit),
                &bundle(vec![event(20, 20, action)])
            )
            .is_err()
        );
    }
    for action in [
        CarryActionV1::Product(crate::account::products::ProductActionV1::Halt {
            instrument: I,
            halted: true,
        }),
        CarryActionV1::Rebase {
            account: A,
            asset: C,
            ratio: "2".parse().unwrap(),
            include_locked: false,
        },
        CarryActionV1::FundingCorrection {
            payment: 1,
            rate: "0".parse().unwrap(),
        },
    ] {
        let mut e = observation(20, 20, 100);
        e.action = action;
        assert!(
            validate_ingress(&request(5, FinancialRetentionV1::Audit), &bundle(vec![e])).is_err()
        );
    }
}

#[test]
fn duplicate_physical_position_and_symbol_aliases_reject_even_with_disjoint_ids() {
    let mut b = bundle(vec![]);
    for e in &mut b.events {
        if let CarryActionV1::Order(OrderActionV1::ConfigureCloseAll(specs)) = &mut e.action {
            let mut second = spec();
            second.policy_id = 8;
            second.task_id = 80;
            second.order_id = 800;
            second.command_id_base = 8000;
            specs.push(second);
        }
    }
    assert!(validate_ingress(&request(5, FinancialRetentionV1::Audit), &b).is_err());
    let mut b = bundle(vec![]);
    for e in &mut b.events {
        if let CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) = &mut e.action {
            let mut alias = binding();
            alias.symbol = 1;
            instruments.push(alias);
        }
    }
    assert!(validate_ingress(&request(5, FinancialRetentionV1::Audit), &b).is_err());
}

#[test]
fn profile_definition_units_product_account_and_spot_mismatches_reject_at_ingress() {
    let binding_changes: &[fn(&mut OrderInstrumentBindingV1)] = &[
        |b| b.definition_revision = 2,
        |b| b.quantity_quantum = q("0.1"),
        |b| b.kind = OrderInstrumentKindV1::Spot { base: C, quote: C },
    ];
    for change in binding_changes {
        let mut b = bundle(vec![]);
        for e in &mut b.events {
            if let CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) =
                &mut e.action
            {
                change(&mut instruments[0]);
            }
        }
        assert!(validate_ingress(&request(5, FinancialRetentionV1::Audit), &b).is_err());
    }
    for change in [0_u8, 1, 2, 3] {
        let mut req = request(5, FinancialRetentionV1::Audit);
        match change {
            0 => {
                std::sync::Arc::make_mut(&mut req.plan).instruments[0].product =
                    FinancialProductV1::Inverse
            }
            1 => {
                std::sync::Arc::make_mut(&mut req.plan).instruments[0].price_domain =
                    PriceDomain::Signed
            }
            2 => std::sync::Arc::make_mut(&mut req.plan).accounts.clear(),
            _ => req.admission = FinancialAdmissionV1::RecordedFact,
        }
        assert!(validate_ingress(&req, &bundle(vec![])).is_err());
    }
    let mut b = bundle(vec![]);
    for e in &mut b.events {
        if let CarryActionV1::Order(OrderActionV1::Configure { profile, .. }) = &mut e.action {
            profile.revision = 2;
        }
    }
    assert!(validate_ingress(&request(5, FinancialRetentionV1::Audit), &b).is_err());
}

#[test]
fn exactly_one_child_and_two_commands_are_reserved_not_neighboring_order_ids() {
    for mut command in [
        place(700, 1, 1, OrderTimeInForceV1::Ioc),
        place(30, 1, 1, OrderTimeInForceV1::Ioc),
    ] {
        if let OrderCommandKindV1::Place(p) = &mut command.kind {
            if p.order_id == 30 {
                p.task_id = 70;
            }
        }
        assert!(
            validate_ingress(
                &request(5, FinancialRetentionV1::Audit),
                &bundle(vec![event(20, 20, OrderActionV1::Submit(command))])
            )
            .is_err()
        );
    }
    for id in [7000, 7001] {
        let mut command = place(30, 1, 1, OrderTimeInForceV1::Ioc);
        command.command_id = id;
        assert!(
            validate_ingress(
                &request(5, FinancialRetentionV1::Audit),
                &bundle(vec![event(20, 20, OrderActionV1::Submit(command))])
            )
            .is_err()
        );
    }
    assert!(
        validate_ingress(
            &request(5, FinancialRetentionV1::Audit),
            &bundle(vec![event(
                20,
                20,
                OrderActionV1::Submit(place(701, 1, 1, OrderTimeInForceV1::Ioc))
            )])
        )
        .is_ok()
    );
}

#[test]
fn no_close_all_preserves_legacy_ingress_and_empty_output() {
    let mut b = bundle(vec![]);
    b.events.retain(|e| {
        !matches!(
            e.action,
            CarryActionV1::Order(OrderActionV1::ConfigureCloseAll(_))
        )
    });
    let mut s = CarrySessionV1::new(request(5, FinancialRetentionV1::Audit), b).unwrap();
    s.advance_through(100).unwrap();
    assert!(output(&s, 100).close_all.is_empty());
    assert!(output(&s, 100).algorithms.is_empty());
    assert_eq!(position(&s), 5);
}

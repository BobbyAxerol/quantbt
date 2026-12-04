//! Strict versioned source metadata decoder, independent of the Python bridge.
use super::*;
use quantbt_domain::generated_owned_execution_contracts as w;

pub fn decode(
    codes: &[i64],
    values: &[f64],
    count: usize,
) -> Result<Vec<OwnedCommandPolicyV1>, String> {
    if count > w::DEFAULT_LIMIT
        || codes.len() != count.checked_mul(w::CODE_WIDTH).unwrap_or(0)
        || values.len() != count.checked_mul(w::VALUE_WIDTH).unwrap_or(0)
    {
        return Err("bounded aligned owned-policy sidecar required".to_owned());
    }
    let (code_rows, _) = codes.as_chunks::<{ w::CODE_WIDTH }>();
    let (value_rows, _) = values.as_chunks::<{ w::VALUE_WIDTH }>();
    let mut rows = Vec::with_capacity(count);
    for (c, v) in code_rows.iter().zip(value_rows) {
        let flags = c[3];
        if flags < 0 || flags & !511 != 0 || v.iter().any(|v| !v.is_finite()) {
            return Err("finite values and known owned-policy bits required".to_owned());
        }
        let has = |flag| flags & flag != 0;
        let role = match c[2] {
            w::ROLE_PLAIN => OwnedOrderRoleV1::Plain,
            w::ROLE_ENTRY => OwnedOrderRoleV1::Entry,
            w::ROLE_TAKE_PROFIT => OwnedOrderRoleV1::TakeProfit,
            w::ROLE_STOP_LOSS => OwnedOrderRoleV1::StopLoss,
            w::ROLE_TARGET => OwnedOrderRoleV1::Target,
            _ => return Err("unknown owned-policy role".to_owned()),
        };
        let protection = if has(w::FLAG_HAS_PROTECTION) {
            Some(OwnedProtectionPolicyV1 {
                take_profit_pct: has(w::FLAG_HAS_TP).then_some(v[0]),
                stop_loss_pct: has(w::FLAG_HAS_SL).then_some(v[1]),
                adopt_inventory: has(w::FLAG_ADOPT_INVENTORY),
                allow_reversal: has(w::FLAG_ALLOW_REVERSAL),
                refill_after_partial_tp: has(w::FLAG_REFILL_AFTER_PARTIAL_TP),
            })
        } else {
            if flags
                & (w::FLAG_HAS_TP
                    | w::FLAG_HAS_SL
                    | w::FLAG_ADOPT_INVENTORY
                    | w::FLAG_ALLOW_REVERSAL
                    | w::FLAG_REFILL_AFTER_PARTIAL_TP)
                != 0
            {
                return Err("owned-policy options require an explicit protection policy".to_owned());
            }
            None
        };
        if (!has(w::FLAG_HAS_TP) && v[0] != 0.0) || (!has(w::FLAG_HAS_SL) && v[1] != 0.0) {
            return Err("unset protection values must be zero".to_owned());
        }
        let target = if c[4] == w::TARGET_NONE {
            if v[2] != 0.0 || v[3] != 0.0 || has(w::FLAG_HAS_LIMIT_OFFSET) {
                return Err("unset target must have zero values".to_owned());
            }
            None
        } else {
            let basis = match c[4] {
                w::TARGET_UNITS => TargetBasisV1::Units,
                w::TARGET_NOTIONAL => TargetBasisV1::Notional,
                w::TARGET_WEIGHT => TargetBasisV1::Weight,
                _ => return Err("unknown target sizing basis".to_owned()),
            };
            if !has(w::FLAG_HAS_LIMIT_OFFSET) && v[3] != 0.0 {
                return Err("unset target limit must be zero".to_owned());
            }
            Some(OwnedTargetV1 {
                value: v[2],
                basis,
                limit_offset_pct: has(w::FLAG_HAS_LIMIT_OFFSET).then_some(v[3]),
            })
        };
        let row = OwnedCommandPolicyV1 {
            source_index: c[0],
            owner: c[1],
            role,
            close_group_on_flat: has(w::FLAG_CLOSE_GROUP_ON_FLAT),
            exclusive_symbol: has(w::FLAG_EXCLUSIVE_SYMBOL),
            protection,
            target,
        };
        row.validate()?;
        rows.push(row);
    }
    Ok(rows)
}

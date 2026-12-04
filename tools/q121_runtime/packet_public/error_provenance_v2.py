"""Pinned static-string provenance for the fixed Packet A native path.

This is source evidence only. It neither imports an account/native module nor
executes a financial request. A qualified error remains financial FAIL.

Frozen semantic witness from the read-only census:
* Engine's only declared dependency is quantbt-domain; domain has none. Both
  Cargo files below are exact bytes. Neither crate has a build.rs.
* All production InvalidInput arguments are direct literals or pass unchanged
  through six invalid helpers and one local bad closure. All 277 helper calls
  in the enclosure are literal-only. Error/Self aliases do not add producers.
* The only NumericContract producer is From<NumericError>; NUMERIC_OVERFLOW
  becomes bare Overflow. NumericError has one struct producer, private error().
  Its 40 production calls use literals, the literal branch at line165, or the
  field forwarded by private identifier(). That field has exactly two literal
  callers, currency and unit. No user identifier value enters an error string.
* Recorded variable-shaped pattern arms consume errors; they do not construct
  them. Clone/Debug derives preserve/format payloads, not manufacture arguments.
* No leak/unsafe/transmute/standard-return producer feeds these arguments.
  The sole source include_str is inside quantity_contract's cfg(test) module.
  The identity macro emits u64 wrappers, not financial/numeric error payloads.
* The 436 direct literal occurrences and 277 helper calls conservatively include
  inline test bodies in non-test-named files. Their union has 637 strings.
  This is a finite enclosure, not a per-request reachable whitelist.

Original roster command, relative to the repository root:
    rg --files rust/crates/quantbt-engine/src rust/crates/quantbt-domain/src
       -g '*.rs' -g '!*test*'
The exclusion is case-sensitive: exclude a relative path if any component
contains 'test'. Sort the retained POSIX paths lexicographically. There are
152 engine and 13 domain files. read_snapshot uses a stricter directory walk
(no ignore-file/hidden-file omission), then requires EXACTLY the embedded
roster, so any additional candidate or symlink is UNKNOWN.

The reference digest hashes, in that sorted order, the ASCII bytes
    sha256(file) + '  ' + relative_posix_path + '\n'
for every retained file. No timestamps, absolute prefixes, or Cargo bytes enter
that digest. Cargo metadata and absence of build.rs are separate required gates.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat


SCHEMA = "quantbt.packet_public.error_provenance.v2"
SCOPE = "ALL15_STATIC_NO_CALLBACK_NO_RISK_FIXED_NATIVE_ENTRY"
SOURCE_ROOTS = ("rust/crates/quantbt-engine/src", "rust/crates/quantbt-domain/src")
SOURCE_ROSTER_SHA256 = "e2cbe90da53144426ebf35bff2256995b618573dbbddf8a3a8d037ea46368950"
QUANTITY_CONTRACT_SHA256 = "f2d0a7b6ab4b70e4508bdd7d0bc6b47b0c2d022a0ae93aba41d7a75217354b4c"
ENGINE = "rust/crates/quantbt-engine/src/"
QUANTITY = "rust/crates/quantbt-domain/src/quantity_contract.rs"
SOURCE_PINS = (
    ("rust/crates/quantbt-domain/src/commands.rs", "14cb744a83f5a37d35ea18511e179cb87fbeb8e598180efac6a737beb23077aa"),
    ("rust/crates/quantbt-domain/src/enums.rs", "5655b55dd5a17237b60f42a12cebb234ae8dcf432bd4a3f12bc1ea6ada577c34"),
    ("rust/crates/quantbt-domain/src/errors.rs", "aa4175838f297d37ec8b6c741377fafa75dab3527dc4b22634d6390e473637ac"),
    ("rust/crates/quantbt-domain/src/generated_contracts.rs", "59f60a5d9dbb373fd6aed8deaa8e95aad4c07deecb3a9f9118dafabc1c6ecc16"),
    ("rust/crates/quantbt-domain/src/generated_product_contracts.rs", "f624b0ad289a32a1f599ebc083f62ec72ef878747e8577766a0f5be5e65118fc"),
    ("rust/crates/quantbt-domain/src/identity_contract.rs", "10b21d3aabaf1b230355205ae3a7d80663cbebadd9a7b8b71685596a5e05a63e"),
    ("rust/crates/quantbt-domain/src/ids.rs", "ca73f338f2195c6afde991b6905d3ec83b36a6a9bb21773734b01b00f84d9dbe"),
    ("rust/crates/quantbt-domain/src/instrument_v2.rs", "92097083aad4087d8c2189a4a3d9d834704842a7ab634e07dc9b43ed2a32e162"),
    ("rust/crates/quantbt-domain/src/lib.rs", "27a2c5a8e6aaff3e761092835429fb6f80350b44105974d415162cf475acc62f"),
    ("rust/crates/quantbt-domain/src/market_v2.rs", "d46b8e8d7e1fb7513cf03fa3316f1b7fc34bf3ae042c4351cb3a5bb400ddd939"),
    ("rust/crates/quantbt-domain/src/numeric.rs", "ed80460ef0c01d0e27a0351ac1df6e9ebc362f6cb70934a9ff20cb221b970b89"),
    ("rust/crates/quantbt-domain/src/quantity_contract.rs", "f2d0a7b6ab4b70e4508bdd7d0bc6b47b0c2d022a0ae93aba41d7a75217354b4c"),
    ("rust/crates/quantbt-domain/src/trace_v2.rs", "f0645cd08a7143f73c5db8a8435c579f4d2da9ca59b78c12b95592099282d156"),
    ("rust/crates/quantbt-engine/src/account/carry/borrowing.rs", "3e953630ad9d6f949b0b2d120b46d10f2dd632bad15ecb5435ad1647be31335a"),
    ("rust/crates/quantbt-engine/src/account/carry/financial.rs", "ad8cb65b9ad42e789e0157b1394d24328c0528ad7a6118d44965378226c9542e"),
    ("rust/crates/quantbt-engine/src/account/carry/fx.rs", "8078258df4267a33be7241b9287db1d833dbcf85924a179f7c46adde5abcdcd8"),
    ("rust/crates/quantbt-engine/src/account/carry/income.rs", "1dffb91ecd4827db15b98b5d1579d1081ce8977baa1f0d28b9bdd6d86c224711"),
    ("rust/crates/quantbt-engine/src/account/carry/math.rs", "86de5a47b278ea90adabf13d3061773f86f7a4d3452977ced288b83ff1f9201b"),
    ("rust/crates/quantbt-engine/src/account/carry/mod.rs", "dcaf1116171d0a29d35a26656ef62010d66b9bcf119989fbee72790e3df6e17f"),
    ("rust/crates/quantbt-engine/src/account/carry/observations.rs", "90837949a1d1ab687af5d2e43c28304570abf841d27e6c10f88b0b50560c979a"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/account_feedback.rs", "246eb9089d89640936e2dfc4e4dd2daa22bfce1c3367dc96a4ddb3d76fda0ec1"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/admission.rs", "a7f61de8aec9ddb80fa087fce2877aba9b88a40cdfdd98d4d6d2fc0ea3ee1b0b"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/algorithm_guards.rs", "f1f74e8bb7c51ae0e590cdfa8af1248918eabe82efba9b645e7158dc5f907ec5"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/algorithm_reports.rs", "04ab3452e9262a796009f4d51e45697fe847e823161ac2ab12e49c6accf625c9"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/algorithms.rs", "8b5188631cc4d82083c79a8e4b4ca082aaf558ab1b219ebee1d1d117b17fa6b8"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/business.rs", "a0effc59b6bc21ffb6ddf29d336ec18270e1875a4b4d7b22e80cdbb03e2ec948"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/control.rs", "c762a919494d1449c799b8f2e420bd846fb166854447745f27e4c5842e85185a"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs", "85e5ff6680c41b577accc1a5ab79df121f682263b86052cf4f89ec308e6e03be"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs", "c07f2f5ceeb2356c304ee6522c4f1e1c79c6ae86e7c28b2022ba91aec85c4598"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/effective_rules.rs", "181df13c33996ba3af941d1fd1bc8bdf6d4378d1a9f52a8968c594ee99317a57"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/emission.rs", "763746d273bea17decb6278ac6e40e51cf64b928b082f1131ab764504563af08"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/fills.rs", "1f5c2d64c20c84a6f11303a79df190f66d2b3a7f984060db453ca64e815644af"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/financial.rs", "6e9e3dffc99bb94a40086a2349b8c40276fcd8c7b244f4e6107ee6ce3d1c7766"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/frontiers.rs", "ac69411870539e7e04f737807ddb4ade7a2775016b85cb3348795668f2112904"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/liquidity.rs", "44821e8d547dfaec658644acb6b80025ea3a5b1b6898a56598f613fa9b337991"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/liquidity_queue.rs", "743ca48b230f16c3f4af6785dc42a4b19dc5169f1006de216ba99657dfe34ddb"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/matching.rs", "b57c78af15344fbb17995bc7b370b63130bf0acf1e98505b155d4c04c7dc8f9b"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/metadata.rs", "b78d2ca824394454b676cc4f0fcb47b1697daebdabd807a7eaf610e3f4a77155"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/mod.rs", "537190c6bdde633f0bce4490a1f6f8b3a25d702b9a96c9a55be1e0958b25431d"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/observed.rs", "ed2af1aafe8def5f1f9c8d22947a985bc29453f157850cea7e92d1231403636b"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/observed/binding.rs", "d1244fa7c3f322bd4ea3821d8cf6ebe041b551265f229d112da7c3b274a4634a"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/adverse.rs", "6650581b7364cb6acb9403d854ffb9f4323b7ddf7e283b48738903dca7073f3b"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic.rs", "faa63de6c371e2bcabf247339b666a2f231f485cb6002dfdb760a5cd15ee4a87"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_helpers.rs", "f98fbb7c322947c8d44fddd2b3d500def056f6468274f0ea517fc2270ddedb3e"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs", "efe224e7e380abe30e4c37e4879d0d9193bcabd506a87a9a8be7e2a63a502116"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/hedge.rs", "2762474267a36f3854a728a4b5edd72d0d58fe5087bb9ecf265707602c3ac8f7"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/lifecycle.rs", "2dd853564e8e47e130bf89c778acce423e8250cd87d4dc3e5892204435808548"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/mod.rs", "de41f6748be5ae3921930aedecabdda2454748b684b5a6229e37d11be656f727"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/runtime.rs", "10bed5ed6a9e524c7527bc0ef6175120bdf2f92cab2a49ae6333320ac3ad1902"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/sync.rs", "0d764c313a26c7a7475352ccbbefb50a64385bbe122c002520eb0322b77db8ed"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/trade.rs", "d9eafaeaa23b951e0be7875d1aab5e1fd7b4d0f2d31b1b2ce8f7a4d5bcbe502f"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/validation.rs", "ecd53743c4f707e01533dac906972242145acc49c1ee87b3fdb7f55df753201b"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/views.rs", "0a29fb86e8e6c07ea08dccb891435252d8f93678e79d67e7fb019a3d9b9dd148"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs", "bf0132a5bed5688d8f735906ebb18357b71974adb86eb0b76a903f1ae0e5fa42"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/reports.rs", "91d4a0f2976ae6d2a584452d4748f842f167574192d5312141d9db8e46d9fe24"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/resources.rs", "1eb1c1468b15804e0513010e2e649cb1d0de8449701a64dd7e14df39fdae9f75"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk.rs", "ba1140c8e0da2e0eba2bca58f3345a13b33b7269e8b5b3d6ad7166859f1335b6"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/completion.rs", "bc60bb0579fae709d5cf85b87c06faaa0fbc2243bc887162d8b75ae238bdf660"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/observations.rs", "b455015105894e0d0e87878c84b9194a25383231fc3855eee92d3b3a2a7d9906"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/pending.rs", "4c6670c8ae697d0f23bd82110d1d6327326171f4bb32949d8b927db1ff2a8418"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/policy.rs", "b5c1eb0aa0faf43f647d2e2d6ccf8b2fef9b1641e21a38befe3257622bd2ec0c"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/price.rs", "0a23169ed4fa9b3c2c4cb725ec719fbe28f18440f6fbfc8ad2dfb59c2b157777"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/request.rs", "02bef7f0d95bebbe5b9b22c769bf39f120efc1906c64d0f444017b5f2e3a492e"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/witness.rs", "026d32a64ee4fc31da776d000673a57a1fd85bbe262a808a35ee0b67b6a8bd79"),
    ("rust/crates/quantbt-engine/src/account/carry/orders/scheduling.rs", "2bfdacd47965002f257f3308f95b103a4b09f51df12ae1c7d0e445a7d987b661"),
    ("rust/crates/quantbt-engine/src/account/carry/runtime.rs", "7f6cf69ba75cb04de2350eaec7cdfeb9cd3529f665bd9a9f599523d10534949b"),
    ("rust/crates/quantbt-engine/src/account/carry/transfers.rs", "b9bfce5beb7a24eaf1bbb99f059a8510077291ca9bc471c684e455067503cc5d"),
    ("rust/crates/quantbt-engine/src/account/carry/types.rs", "5cf3d46e412fda01d16dc45c2f2dfe95c960b4ca1653259cdd1b9a12cf54ad68"),
    ("rust/crates/quantbt-engine/src/account/linear_v1.rs", "e38f2d416dbc3d6f32d985da81084302a9cf032742c5f65a4781b2cc9fb8f843"),
    ("rust/crates/quantbt-engine/src/account/mod.rs", "94fed1a32056bd6ad44da60275d6c704305294093a6f785de83a033acc2d776b"),
    ("rust/crates/quantbt-engine/src/account/native_currency/corrections.rs", "4d5f9b519943f8f8877befb8c82d08e66e1e54c2a98beef5aa9b9abe16c359fd"),
    ("rust/crates/quantbt-engine/src/account/native_currency/effects.rs", "fc5788e28d9a11d610609a68071f6b4372531ea5ba74df6670d14395fda63458"),
    ("rust/crates/quantbt-engine/src/account/native_currency/fees.rs", "276e74914d22022f0359658790b6c3ff5e19dd24a4b507582dcef056e51e3adb"),
    ("rust/crates/quantbt-engine/src/account/native_currency/history.rs", "b0958046b4bd2cd49d76b0bd2d07b4e3ee35c100d70ede474652406cbfe6489c"),
    ("rust/crates/quantbt-engine/src/account/native_currency/mod.rs", "e8488c8986847b781b7df097b319aaeae25e298c841972e2f9e10c2698c27fa2"),
    ("rust/crates/quantbt-engine/src/account/native_currency/observations.rs", "309ddbdc47b23a6d91341fe6e753eec057020b510f1b64de63b9f4fef73d87bb"),
    ("rust/crates/quantbt-engine/src/account/native_currency/observed_view.rs", "4dda1f11be3f2ee7a0ac117f7c40101451790757cc993c687c498e85c40f338a"),
    ("rust/crates/quantbt-engine/src/account/native_currency/operations.rs", "ba91ce8fa48cc10e4cff25072f07f0433bf1867e500768739e23590c519fcaa1"),
    ("rust/crates/quantbt-engine/src/account/native_currency/product_operations.rs", "6113887f76969054413e217be5b69bbbecfeb6b719a7daa87357ff43327908f8"),
    ("rust/crates/quantbt-engine/src/account/native_currency/replay.rs", "bf9d74229f31fa88e5e3ef286902b705ef62237c404c13a58729464df46b85e0"),
    ("rust/crates/quantbt-engine/src/account/native_currency/transaction.rs", "7630f921da86467c5450059ccae0aa340c19bf8cabb497d3e995c6d3587d3294"),
    ("rust/crates/quantbt-engine/src/account/native_currency/types.rs", "dcc0eed0c9d5b49e2ad83e03cd49c5f2df0216ce3ea58396bc4155b5e68856c9"),
    ("rust/crates/quantbt-engine/src/account/native_currency/valuation.rs", "0acccfe7ea8015c5120f76cc3f271bad809ba5214192d82bda5c947a4c77d1a4"),
    ("rust/crates/quantbt-engine/src/account/positions.rs", "4d7f64a06a8cf1c60609c39c0380145741f95632ed786c7b545c3ebf62801e7c"),
    ("rust/crates/quantbt-engine/src/account/products/lifecycle.rs", "7add5f90c3411630bff0f49d3a0a3aa6d16d8c155eb6735ac4e6e135d41ac999"),
    ("rust/crates/quantbt-engine/src/account/products/mod.rs", "956e58134a4584604dad3f37741afb00053cb851c7282933989e4f72160e8706"),
    ("rust/crates/quantbt-engine/src/account/products/residual.rs", "10773da33954ed09bb1e3759108fdd71667f5d6c7a082f667fb9b7ff4d1528b8"),
    ("rust/crates/quantbt-engine/src/account/products/risk.rs", "8da7b1d3e1030c74651c5e8e69f96d0bd6925cff9e1a7fddf51daee8c51dd864"),
    ("rust/crates/quantbt-engine/src/account/products/settlement.rs", "b26ddd6dd8bc34bb1f099cd6cf751c5a062bbaa7642e06eb115ad57309dbaa6b"),
    ("rust/crates/quantbt-engine/src/account/products/types.rs", "ce4b27eed7ca8fc2d1d87e417b90c5e51943f1fc530bb6b243e7803618162741"),
    ("rust/crates/quantbt-engine/src/account/risk/assessment.rs", "1629775dbe5e060d64dbd7815dd0c30ac799edd5c7a654fb237c189cdb72224b"),
    ("rust/crates/quantbt-engine/src/account/risk/cache.rs", "dd071c7df1d9f0737dd7c2f7d15ec81905700674bd6d089d839dd9999291123f"),
    ("rust/crates/quantbt-engine/src/account/risk/envelope.rs", "8903534b355910a3e0eacd1c0a783dd65aa94e82ebb623e8e31781dc3a939226"),
    ("rust/crates/quantbt-engine/src/account/risk/liquidity.rs", "588d581cb4f4f6fbd72edf799535490746260fdb375c9605dfb1ff1a3155f2a6"),
    ("rust/crates/quantbt-engine/src/account/risk/mod.rs", "1df949407134d2935daba2b1ff9d25a11326cebf9fc2d9de739aa9b46c6ef722"),
    ("rust/crates/quantbt-engine/src/account/risk/planner.rs", "ee415d7c373899169e29e3e10286664d34492adbc2b9bd024aeb9087bb8a39a4"),
    ("rust/crates/quantbt-engine/src/account/risk/types.rs", "613cfce87cc684c74dae6374c4de0e8b27e27a650c3e760324e5b38a21aed397"),
    ("rust/crates/quantbt-engine/src/account/risk/validation.rs", "4dd56158fbbc8e2ea9797f186b5274d22402f154254ee23486cbdfa1cd113fcf"),
    ("rust/crates/quantbt-engine/src/execution_model.rs", "97a148508d8303a055a4153de4ce2fe40142900cb65a136a0461136ceb705a7d"),
    ("rust/crates/quantbt-engine/src/fill_replay.rs", "f45f8cc04d717a3b2d5b8d418ef3625f4d4b6514b85bbbbbb5fd5b94eefdd1b5"),
    ("rust/crates/quantbt-engine/src/legacy/mod.rs", "8c017f3b8c88c41a72b353ba53b9f550620eb961cffbc75a860ce14a4ed36492"),
    ("rust/crates/quantbt-engine/src/legacy/types.rs", "a665caa229a2b283c76c14ff904428a2645d8849e0548c9d66ef30f009f2608f"),
    ("rust/crates/quantbt-engine/src/lib.rs", "fd9e6c84d0fdaf0d60852d5b63395cee4705f569d07e7784cc1a41f82c526a06"),
    ("rust/crates/quantbt-engine/src/market.rs", "7fee7bc612ec102a06476f5db45a1e35e03e0d2ec4aba4d044f5d1a5d1387a60"),
    ("rust/crates/quantbt-engine/src/metrics_v2.rs", "8a4e937e7c2571e8e7009c14a30792b922e010011ab378da91255c901391309e"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/execution.rs", "a257bb79207e14f06ab790d8fd24a91c542032b0dc3b947d01c5f6dd77063f4c"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/mod.rs", "013ab3687f13aaef659d6e999f9e554078815e51206cbfb7b0eee7be87f0581b"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/protection.rs", "8d3162ad9a9db4f8b269d2bf6dd44f6ac1befdf1357d0d40ba69d9e2126e2fd1"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/references.rs", "0e9e7e85df3bd4537973f995f159ae1810f85fbf885dfd82c8b2d3a7f6b91c42"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/reports.rs", "a45c980825b42ad46b3a1e3fb9b0adae72d27304e020190f214e7703b598b413"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/state.rs", "04e77e3977ced485d2adf40404e81ce1fc9ce4f4f1bce5f4b3c5bbe8277a23a8"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/types.rs", "67a14e2679d55c18994da172f6351ceb2f627ef7ffd37565f1b9ec3f27bb13de"),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/validation.rs", "a1d4924f8db17175d1712835be1748484b893876f00d92b9907c0523147919ee"),
    ("rust/crates/quantbt-engine/src/orders/aliases.rs", "38ec71bf3328dcc1f4fa57f68c2e027f13e5a82e8cd59ecae0291454e9fca862"),
    ("rust/crates/quantbt-engine/src/orders/arena.rs", "edcd558feb6432e2f36f682ebe3524d9ef4bdf74ec99f6c31b2e3ce3979798f8"),
    ("rust/crates/quantbt-engine/src/orders/budget_v1.rs", "5d896410e971a3913b61fed47dd9c58a29f742485f2d12a48b90e4490bbce93b"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/algorithm_output.rs", "5b0f56f4c3507e2896d4ef98b0d9840f0fb20d00f015d846dc3839d48a2eb6d6"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/business.rs", "30699357cf84a53337754e90ec706e798ba5f6b85c4d0dc974997c2d99a9e44a"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs", "0d983cf64238c494a280f168ca5ef6a83269c1b43ce354ce89a7f36b5b874cf9"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/financial.rs", "8e5a86593789774a8a443cb4423fcfe4a3c5388b3b905b7053375e8281c90f35"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/frontiers.rs", "333d46a0787b85cba72099700452008374e832dc6f804c002ffc7d19650f64aa"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/mod.rs", "ba3af3c1b1c77d951c8360c6c6d90dabf45a8e523065fededa8bb804e32f8969"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/output.rs", "310cd17024834b6f7e74b207e4b8110e4c694b80b1cd65c978f7283428afe390"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/package_output.rs", "fa56d7f67dda90596a9db605c6eab653cff7d5989038fbd7387f756645e39c2a"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/state.rs", "0cd1435a7cab1b6f05e03edb589f0740b0e36a41321decffa8e2cfd5ba7e3187"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/submission.rs", "078161c6fe44e541a5a6985db9ad20c9075885b15cdd0b66336237df637410c6"),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/types.rs", "88e4a6b3ec4f87fbeb2230ce6270479eda0977e50d75a422f22589cbc00f1272"),
    ("rust/crates/quantbt-engine/src/orders/indexes.rs", "823399a939a0791cd303b4f95882fd0edfef2ebb22ed04b0ad0d921a9f496cbd"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/commands.rs", "9490702012587c992b0efa67bc944450fa5d6f15b247c73c8038cc8c27b08caf"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/mod.rs", "0d7c0e733d3f5fc74759b27c0bde160c0b4d6835d352cf5e98c4e90cae72ee10"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/ordering.rs", "cd6d0b3b536351d5f6c6a639447d36e41f2c3732e6600f99a3cad19e5b847242"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/protocol.rs", "5b0f46ec03241098626c04f64f9d389c1a3a88bdf9b6bce3f12979c002663c9c"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/reports.rs", "e8b5ab5f8318a31a2ec9247d56fc807a3e65c64f4b352d1b5c67d9e88e53d74f"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/state.rs", "f8f86e4a28df3d600029afc9ed16b5638d877215ebff4c47a2379893d1cd8736"),
    ("rust/crates/quantbt-engine/src/orders/lifecycle_v1/types.rs", "55b375e9e681a2491dc0fea78205309955d99214cdcd1f13465e8fc30f2358e6"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs", "fa67050967c010973b4eaacde9f765190afe394ac827e945ed49751ebe322e53"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/events.rs", "3ced731bc4a2753f63bd9feef097b7bf41d557fa23e67fb3a0ff8bd8e8c001a0"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/mod.rs", "c5fc575cdc7d4bbd258900621ec45b4d96f702265e46135cc30d79622e2954fc"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue.rs", "e8725d24d4937924d59c73e3950ac336a03eccea29c4ba3f2aa9237b3cf5f22f"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/bounds.rs", "c0cead2c281cafd8ee0a7b1748732e25609b63e2f9e31afe49fc7f0e4ff495c5"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/cursor.rs", "8738e3ca255ffd37ce3b21317478b471db19b12e2474ae1994c9c8a3f79ba302"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/qualified.rs", "26d99d56fafce670c8f0486865215b17c4cf41e56ae1cbc9e6ab60bd08f7384d"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/trade.rs", "24a9a6e58378075b6e34f53265c793d903a91fa2a64f08efc1b28f4ccbbd1f4c"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/transaction.rs", "312300231ed2eae0c81af12e279de8491bf82f91cf7fc29a306fffd159b3e555"),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/types.rs", "bda7342215e47bcd9cb6483888fbe1d90a38e5468b7f3f863b0de95e27307762"),
    ("rust/crates/quantbt-engine/src/orders/mod.rs", "71d74c79107d67c939af96378ba02eabdbd6f239ce3d5f32a6bfe7207adcb86d"),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/frame_delta.rs", "18b1e29678cac8a2800c8a32f9a5c35ac1aca8ac84886b5bca874f167c28f482"),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/math.rs", "720de27dafc816b5543706854ca4e5e5c27d441a778ab6cf3bb66bf933e885be"),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/mod.rs", "a3a370c28ef8242d1d666ba8babc0fc6d851cde6969d050babefdd752f36f415"),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/types.rs", "55e07db4012e0b57891ad7536bc38f6ea95e641edf9ae975664a7d1f8f1baff8"),
    ("rust/crates/quantbt-engine/src/orders/received_v1.rs", "1ca1f58bc63cccf772d831743fb373012ed288bdd886d81048b6e5e626275416"),
    ("rust/crates/quantbt-engine/src/orders/received_valuation.rs", "f5aacdff70621cca4f3e608770591fe53240101bb9b4eb71be50b8f229b20a16"),
    ("rust/crates/quantbt-engine/src/output/mod.rs", "74aafb65bc0b54220b154b25d67505ed9b658356f27f0bb98a13ca80362f068d"),
    ("rust/crates/quantbt-engine/src/output/sinks.rs", "78a9613210cadcb8ecc18157dc53a86cd3f54adcf147dd08e8985f738d9fceec"),
    ("rust/crates/quantbt-engine/src/output/static_tape.rs", "70eeb88d0a6995af6ff197a1276341a783b5aa1b1f61a542f20229e325dca64f"),
    ("rust/crates/quantbt-engine/src/runtime_profile.rs", "8c7418197cd00197ff08ff2b5168ccba483a473049915a8cd4f82a6f3d3130bb"),
    ("rust/crates/quantbt-engine/src/session.rs", "13b748c38081b983257ab6e2a13b94acb088c63fdbd6423012169863f30808c5"),
    ("rust/crates/quantbt-engine/src/session/causal_clock.rs", "579f8e8992857812a852706faf3701b5ee37af87087099c21c9a6b283228b0cc"),
    ("rust/crates/quantbt-engine/src/session/causal_clock/append.rs", "6c87feea5b6373bf3056da28c08e3575e0d3d5b796e16d8e996e61b07514cc19"),
    ("rust/crates/quantbt-engine/src/session/causal_clock/generated.rs", "2ca711519dfcb5929475fa7ee9e9bdb2323026d1fd42b2c8d2107f97286ca159"),
    ("rust/crates/quantbt-engine/src/session/causal_clock/ready.rs", "7ce9ee34c14ff65a0baabaf175752666f22c6906a94ea1d4919aacb9828f13ad"),
    ("rust/crates/quantbt-engine/src/session/checkpoint.rs", "9969a342ed6a049a7066444ccde8f2bcd74130c1c4a8c3c42c35a2a2ff1f7dd0"),
    ("rust/crates/quantbt-engine/src/session/runtime.rs", "156e47c954f195c45d5682dc35849e0cde35254b602d5d85c1d64eb9db7cd70d"),
    ("rust/crates/quantbt-engine/src/session/scheduler.rs", "08b263d636e31a52bfb3606db2e95c3d50d2088ea081a16f5956ce038fcc80ec"),
    ("rust/crates/quantbt-engine/src/session/transaction.rs", "6a1dcb6c63b91ff0730ac6c94f15731ed724d701825089c649855b18b3b41ea4"),
)

INVALID_INPUT_LITERALS = (
    "ATOMIC_BAR_CONDITIONAL_UNSUPPORTED",
    "ATOMIC_CHILD_ADMISSION_REJECTED",
    "ATOMIC_CHILD_NOT_FULLY_FILLED",
    "ATOMIC_CHILD_SUBMISSION_REJECTED",
    "ATOMIC_CROSS_SETTLEMENT_FX_UNSUPPORTED",
    "ATOMIC_DEPENDENCY_POST_ONLY_OR_REPEATED_SYMBOL_UNSUPPORTED",
    "ATOMIC_DEPTH_FILL_REJECTED",
    "ATOMIC_EMPTY_PACKAGE",
    "ATOMIC_FEEDBACK_CAUSE",
    "ATOMIC_FEEDBACK_IDENTITY",
    "ATOMIC_FEE_FX_UNSUPPORTED",
    "ATOMIC_FINAL_CURRENCY_SHORTFALL_WORSENED",
    "ATOMIC_FINAL_NAV_DEFICIT",
    "ATOMIC_FINAL_RISK_SHORTFALL_WORSENED",
    "ATOMIC_FINAL_RISK_UNAVAILABLE",
    "ATOMIC_FINANCIAL_LEG_UNSUPPORTED",
    "ATOMIC_INSUFFICIENT_MATCHED_PORTION",
    "ATOMIC_MISSING_FILL_PRICE",
    "ATOMIC_MISSING_FILL_ROLE",
    "ATOMIC_NO_IMMEDIATE_LIQUIDITY",
    "ATOMIC_PACKAGE_NOT_PENDING_OR_ELIGIBLE",
    "ATOMIC_POLICY_QUOTE_MISMATCH",
    "ATOMIC_QUOTE_ALLOCATION_NET_MISMATCH",
    "ATOMIC_QUOTE_CONTRACT",
    "ATOMIC_QUOTE_EXPIRED_REVOKED_OR_SIZE",
    "ATOMIC_QUOTE_ID_IMMUTABLE_EXCEPT_REVOCATION",
    "ATOMIC_QUOTE_MISSING",
    "ATOMIC_QUOTE_RATIO_OR_PRICE",
    "ATOMIC_QUOTE_RECEIPT_UNCERTAINTY",
    "ATOMIC_QUOTE_UNAVAILABLE",
    "ATOMIC_QUOTE_UNKNOWN_PACKAGE",
    "ATOMIC_REQUIRES_FIXED_LOTS",
    "ATOMIC_REQUIRES_PLACE_TEMPLATE",
    "ATOMIC_RISK_BYPASS_NOT_SUPPORTED",
    "ATOMIC_RISK_CONFIGURATION_CHANGED",
    "ATOMIC_RISK_TEMPLATE_UNSUPPORTED",
    "ATOMIC_RISK_UNIT_OR_HORIZON_CHANGED",
    "ATOMIC_SIGNED_NET_LIMIT",
    "ATOMIC_STALE_OR_INELIGIBLE_LIQUIDITY",
    "ATOMIC_STP_CANCEL_TAKER",
    "ATOMIC_UNPLANNED_ATTEMPT",
    "ATOMIC_UNRELATED_FILL_IN_WORKSPACE",
    "ATOMIC_UNSUPPORTED_SCOPE_OR_UNITS",
    "FX invalidation currency/fees",
    "FX invalidation reason",
    "FX numeraire",
    "FX observation",
    "FX observation action",
    "FX observation currency/fees/clocks",
    "FX witness precedes opening valuation",
    "SELL risk completion quantity changes with price",
    "SELL risk repricing cannot prove net-proceeds monotonicity",
    "SELL risk repricing requires a price-invariant lot lattice",
    "SELL risk repricing requires fixed-lot demand",
    "SELL risk repricing requires quote collateral policy",
    "SELL risk repricing with discontinuous collateral tiers unsupported",
    "SELL risk repricing with dynamic fee tiers unsupported",
    "SELL risk repricing with price-dependent third-currency fees unsupported",
    "SELL scenario risk repricing requires linear unit collateral",
    "SELL scenario risk repricing with cash FX/haircut shocks unsupported",
    "UNBOUNDED_SELL_RISK_PRICE",
    "account feedback causal batch",
    "account feedback frontier",
    "account feedback times",
    "account receive frontier",
    "admitted command lost order",
    "algorithm action bound",
    "algorithm actor mismatch",
    "algorithm amendment revision",
    "algorithm amendment state",
    "algorithm bracket prices/targets",
    "algorithm canonical quantity snapshot",
    "algorithm chase bounds",
    "algorithm chase initial reference",
    "algorithm configuration lifetime/capacity",
    "algorithm cumulative regression without correction",
    "algorithm duplicate reference price level",
    "algorithm entry expiry",
    "algorithm entry side/demand",
    "algorithm entry style",
    "algorithm external cancel child",
    "algorithm external control must be cancel",
    "algorithm latency initialization",
    "algorithm lifetime bound",
    "algorithm observation price",
    "algorithm observation source",
    "algorithm observation source kind",
    "algorithm price grid",
    "algorithm price/grid",
    "algorithm protection overcommitment",
    "algorithm quantized zero price",
    "algorithm reference depth unavailable",
    "algorithm reference invalid/stale/unavailable",
    "algorithm reference level/age",
    "algorithm report command identity",
    "algorithm report frontier",
    "algorithm report identity/times",
    "algorithm retrograde actor frontier",
    "algorithm signed closed ID range",
    "algorithm slicing bounds",
    "algorithm split target order/quantity",
    "algorithm split targets exceed original demand",
    "algorithm stop expiry exceeds template GTD",
    "algorithm stop expiry outside submit/deadline",
    "algorithm symbol binding",
    "algorithm template off effective grid",
    "algorithm tick multiple",
    "algorithm time range",
    "algorithm time/instrument binding",
    "algorithm trailing bounds",
    "algorithm trailing nonpositive stop",
    "algorithm trailing trigger",
    "algorithm unknown child report",
    "all-grants API conflicts with active print cursor",
    "ambiguous completion fee role",
    "ambiguous completion numeraire/packets/volume fees",
    "another print cursor is active",
    "arrival reference requires native actor frontier",
    "atomic financial-leg combination unsupported",
    "atomic package requires fixed-lot trade graph",
    "bar event requires BarConditional fidelity",
    "bar intervals overlap or move backwards",
    "bar model has no observed queue prints",
    "bar requires explicit finite participation ppm",
    "bar requires nonnegative volume and close strictly after open",
    "bar resynchronization requires empty explicit reset snapshot",
    "book updates are not bar-conditional events",
    "borrow terms/rate/time",
    "business place rejection conflicts with committed acceptance/fill",
    "business response command identity/frontier",
    "business response command kind",
    "business response configuration frontier",
    "business response identity/clocks",
    "business response order",
    "business response plan bounds",
    "business response requires locally admitted pending command",
    "business response revision mismatch",
    "callback session requires actor-paused advance",
    "capital scopes",
    "carry causal/source ordering",
    "carry clock dispatch",
    "carry clock limits",
    "carry horizon",
    "carry identity/time namespace",
    "carry requires local economic fill clock and reserved ID namespace",
    "carry valuation binding dimensions",
    "carry/request version or capacity",
    "changed order report identity",
    "claim exceeds receivable custody",
    "claim payment amount",
    "committed order-risk price dimensions differ",
    "committed order-risk price numeraire mismatch",
    "completion dust",
    "completion requires a bounded independent full-fill packet",
    "conflicting liquidity source identity",
    "conversion assets must differ",
    "correction lacks financial execution identity",
    "correction would create a negative execution magnitude",
    "cross-package identity namespace overlap",
    "crossed or locked displayed book",
    "cumulative correction source mode",
    "declared acceptance failed native admission",
    "definition must retain canonical price/quantity encoding; declare a positive tradable tick multiple",
    "definition revision/alias mismatch",
    "definition source/effective clock mismatch",
    "definition transition unavailable or non-increasing",
    "delta creates negative displayed lots",
    "depth fill revision",
    "depth fill violates accepted limit",
    "depth price/quantity/grid/band",
    "direct and derived interest require separate interval ownership",
    "duplicate fee source",
    "duplicate price/side within liquidity event",
    "duplicate received balance effect",
    "duplicate received position effect",
    "duplicate risk action ID",
    "duplicate risk factor ID",
    "duplicate risk packet operation ID",
    "duplicate risk scenario ID",
    "duplicate/invalid transfer claim",
    "duplicate/stale/invalid working definition order",
    "economic definition change needs qualified transformation",
    "effective fee currency/minimum",
    "effective fee rule capacity",
    "effective fee schedule capacity",
    "empty order risk execution price domain",
    "empty risk completion envelope",
    "enable callbacks before order execution",
    "execution and financial correction targets differ",
    "execution correction requires a financial correction",
    "execution lost financial identity",
    "execution quantity and actual financial lots differ",
    "execution report/event clocks differ",
    "external algorithm child amendment unsupported; policy owns revisions",
    "external command overlaps algorithm namespace",
    "external command overlaps package-owned namespace",
    "external source cannot assign native economic ordinal",
    "fee has no financial account",
    "fee profile configuration lifetime",
    "fee reserve requires exact positive lot blocks",
    "fee revisions/effective times must strictly increase",
    "fee tiers require a zero base and bounded capacity",
    "fee volume requires positive actual execution notional",
    "fee volume scope has no quote/settlement binding",
    "fee volume scope/native quote unit mismatch",
    "fee volume thresholds must strictly increase",
    "fee-volume profile requires order-bound executions; direct market facts need explicit volume reconciliation",
    "fill before known product definition",
    "fill lost shared liquidity",
    "fill without accepted revision",
    "financial action has no supported reference field",
    "financial execution account/side mismatch",
    "financial execution does not bind the declared order instrument",
    "financial execution price must be positive ticks",
    "financial feedback without actual event",
    "financial marker precedes its canonical account feedback",
    "financial observation cell budget",
    "financial observation plan",
    "financial plan",
    "financial reference has no actual event",
    "financial reference has not become available to package actor",
    "financial reference must be an explicit dependency ancestor",
    "financial replay version",
    "financial resource debit exceeds allocated net output",
    "financial sizing requires a financial node",
    "finish active print before advancing queue command clock",
    "finish active print before losing queue priority",
    "finish active print before resting another order",
    "fixing before product definition",
    "funding correction revision",
    "funding needs linear entitlement and valid reference",
    "generated order causal batch",
    "hedge factor/risk numeraire mismatch",
    "hedge place template",
    "hedge requires lot-sized trade template",
    "hedge revision identity",
    "hedge revision must advance",
    "hedge trade template",
    "identical spot currencies",
    "incomplete canonical position history",
    "incomplete order risk envelope",
    "incomplete received economic projection",
    "incremental execution and financial price/quantity differ",
    "initialize algorithm submit latency before arrival wake",
    "instrument definition",
    "invalid displayed-overlay invariant",
    "invalid order lifecycle transition",
    "invalid order risk price grid",
    "invalid queue amendment quantity",
    "invalid queue reset displayed estimate",
    "invalid working quote demand",
    "invalidate or finish active print before queue reset",
    "inverse order arithmetic unsupported in modeled profile",
    "inverse risk mark domain",
    "late borrow terms need authorized correction",
    "late rebase requires a qualified historical entitlement",
    "late settlement requires unchanged qualified position vintage",
    "late yield requires a qualified historical entitlement",
    "lifecycle claim requires its payment event",
    "linear fee witness requires configured gross risk",
    "linear fee witness requires linear unit quote collateral",
    "liquidity V1 requires positive price ticks",
    "liquidity configuration lifetime",
    "liquidity consumption exceeds accessible capacity",
    "liquidity consumption must be positive",
    "liquidity invalid until new-epoch reset snapshot",
    "liquidity level/age bounds",
    "liquidity not configured",
    "liquidity query precedes current source frontier",
    "liquidity receipt source kind",
    "liquidity side must be +1 or -1",
    "liquidity source event",
    "liquidity symbol binding",
    "locked redemption requires its lifecycle event",
    "mark domain",
    "mark observation",
    "missing FX feedback source vintage",
    "missing account receive frontier",
    "missing bar participation",
    "missing borrow terms",
    "missing callback decision event",
    "missing committed fee tier",
    "missing completion risk profile",
    "missing completion snapshot",
    "missing decision",
    "missing decision event",
    "missing decision frontier",
    "missing fee execution frontier",
    "missing financial dependency",
    "missing financial node",
    "missing financial reference node",
    "missing financial source event",
    "missing funding entitlement",
    "missing hedge",
    "missing hedge mandate",
    "missing hedge submission",
    "missing official fixing",
    "missing order clock frontier",
    "missing order owner",
    "missing order receive frontier",
    "missing order risk binding",
    "missing order risk price grid",
    "missing package hedge node",
    "missing package resource consumer",
    "missing package resource source",
    "missing package source frame delta",
    "missing package trade node",
    "missing per-operation position observation",
    "missing priced residual witness",
    "missing received FX authority",
    "missing received display frame",
    "missing received risk frame",
    "missing reduce-only risk unit",
    "missing residual mandate",
    "modeled opportunity units/price/age",
    "modeled quote package requires signed net constraint",
    "negative absolute displayed lots",
    "negative distribution requires explicit loss contract",
    "negative opening committed fee volume",
    "negative order fee minimum",
    "negative quote budget or spend",
    "negative spend",
    "nested/cyclic share ratio unsupported",
    "no active order callback",
    "no currently available effective fee schedule",
    "no eligible order decision view",
    "no feasible completion state",
    "non-depth event must not carry depth updates",
    "nonfinite decimal conversion",
    "nonfinite lot exposure",
    "nonlatest cumulative correction requires an execution-detail reconciliation contract",
    "nonnegative package capacity required",
    "nonnegative resource count and positive lot multiple required",
    "nonpositive share ratio",
    "nonzero exposure per lot and nonnegative lot capacity required",
    "observation completion frontier",
    "observation opening after input event",
    "observation operation frontier",
    "observations before session advance only",
    "observed L1 cannot supply multiple price levels per side",
    "observed L1 permits exactly one accessible level per side",
    "off-grid pricing PnL",
    "official fixing role/window/domain",
    "opening liability/custody",
    "opening position",
    "operation knowledge order",
    "opportunity symbol",
    "order ID",
    "order alias range",
    "order amend shape",
    "order budget bound/price",
    "order callback command bound/state",
    "order callback session not ready",
    "order callback submission boundary",
    "order clock dispatch",
    "order command transition",
    "order execution detail attribution",
    "order fee currency/minimum",
    "order fee rule capacity",
    "order financial binding",
    "order financial report account",
    "order history limits",
    "order input horizon",
    "order money binding",
    "order owner already configured",
    "order place shape",
    "order profile requires positive linear/premium instrument",
    "order profile/initialization bounds",
    "order receive frontier",
    "order report ID sequence",
    "order report identity/time/quantity",
    "order risk candidate must have accepted working terms",
    "order risk candidate physical account mismatch",
    "order risk cannot rewind its configured frontier",
    "order risk completion envelope exceeds eight packets",
    "order risk fee witness rule mismatch",
    "order risk initial deficit requires a nonreversing risk reduction",
    "order risk introduces native currency shortfall",
    "order risk liquidity horizons differ",
    "order risk liquidity identity mismatch",
    "order risk margin unavailable",
    "order risk packet crosses physical accounts",
    "order risk packet must be available at its preflight frontier",
    "order risk packet needs a fill",
    "order risk packet needs one same-side principal across price levels",
    "order risk requires configured orders",
    "order risk scenario frontier differs from base",
    "order risk template commitments lack accepted-order identity mapping",
    "order risk template liquidity horizons are invalid",
    "order risk unit identity mismatch",
    "order risk valuation/profile unavailable",
    "order risk worsens maintenance deficit",
    "order side must be -1 or +1",
    "order submit transition",
    "order symbol binding",
    "order-risk observations require configured orders",
    "order-risk observations require initial risk policies",
    "order/instrument quantity quantum mismatch",
    "orders not configured",
    "original execution cannot carry a correction",
    "package actor mismatch",
    "package borrow collateral/profile unavailable",
    "package borrow liquidity identity mismatch",
    "package borrow margin unavailable",
    "package borrow risk identity mismatch",
    "package borrow scenario frontier",
    "package borrowing cannot rewind risk frontier",
    "package borrowing requires configured account risk",
    "package bounds/clock",
    "package command/order namespace overflow",
    "package command/order namespace overlap",
    "package configuration lifetime/capacity",
    "package dependency cycle/missing node",
    "package dependency missing",
    "package dependency/not-before bounds",
    "package financial action crosses account ownership",
    "package financial action/fee capacity",
    "package graph cycle",
    "package hedge contract",
    "package market frame identity",
    "package node has no resource contract",
    "package output template",
    "package overlaps algorithm namespace",
    "package recovery risk unavailable",
    "package requires model-proposal scope/account/clock",
    "package requires place template",
    "package resource allocations exceed actual source output",
    "package resource must reference dependency ancestor",
    "package resource scope/fraction",
    "package resource units/fraction",
    "package risk FX binding",
    "package risk FX source domain",
    "package risk recovery requires configured risk",
    "package signed limit/currency pair",
    "package source output already allocated or revised below allocation",
    "package trade account/symbol/task",
    "package trade demand/account",
    "package trade requires a place template",
    "package trade requires a trade node",
    "package trade requires place template",
    "package trade symbol",
    "partial transfer count",
    "participation ppm is only implemented for BarConditional",
    "pending SELL risk repricing requires deficit-free baselines",
    "pending order risk completion has ambiguous fee role",
    "pending order risk completion is untradable dust",
    "pending position completion requires configured risk",
    "pending reduce-only completion requires path-dependent sizing",
    "pending zero completion binding/price mismatch",
    "pending zero completion fee profile unsupported",
    "pending zero completion fee role mismatch",
    "pending zero completion has no valid positive lattice block",
    "pending zero completion is not budget constrained",
    "pending zero completion quote budget mismatch",
    "position history knowledge frontier",
    "position lots",
    "position price domain",
    "position-risk-increasing order requires configured risk",
    "positive algorithm trigger observation",
    "positive amount required",
    "positive borrowing required",
    "positive fill quantity/price required",
    "positive financial resource demand required",
    "positive order lots/price required",
    "positive order price required",
    "positive repayment budget",
    "premium-paid option cannot cash vary",
    "principal reserve requires exact positive lot blocks",
    "product convention/calendar/unit binding",
    "product is not tradable at this frontier",
    "product lifecycle action",
    "product payable requires its settlement payment",
    "product settlement operation",
    "protective policy requires an entry template",
    "qualified print execution precedes source frontier",
    "qualified print has no source book",
    "qualified print invalidated by source gap or epoch reset",
    "quantity-changing execution requires an actual financial fact",
    "queue needs explicit epoch reset",
    "queue preview requires an aggressor trade print",
    "queue print has no reconstructed book",
    "queue print is not the current valid source frontier",
    "queue print lots must be positive",
    "queue requires positive own and nonnegative external lots",
    "queue reset missing working price",
    "queue reset requires later epoch and nonretrograde time",
    "quote bracket/trailing is unsupported",
    "quote budget overrun",
    "rebase reserved units/native debt needs qualified profile",
    "received display identity",
    "received projection capacity",
    "received projection frontier",
    "received risk view cannot preview financial actions",
    "received valuation numerical uncertainty",
    "recorded execution definition revision mismatch",
    "recorded execution financial identity/clock",
    "recorded executions require explicit fee-volume/definition revision reconciliation",
    "recorded quote-budget executions require a qualified source unit contract",
    "recorded reports cannot mix with declared business responses",
    "redemption custody exceeds locked balance",
    "redemption partial amount",
    "redemption payment",
    "redemption terms/quote",
    "replay beyond requested frontier",
    "requested fault stage is not visited by this batch",
    "residual factor unit",
    "residual identity/observation",
    "resolve current order callback before advance",
    "resource financial action must spend matching available currency",
    "resource lot sizing requires a declared bounded price",
    "resource quote-paid fees require fee-inclusive buy demand",
    "resource trade requires matching spot input currency/units",
    "retrograde account feedback",
    "retrograde carry frontier",
    "retrograde generated order event",
    "retrograde observation",
    "retrograde order horizon",
    "retrograde queue clock",
    "retrograde queue invalidation",
    "retrograde residual observation",
    "retrograde/conflicting FX witness",
    "risk FX numeraire",
    "risk FX numeraire derivative",
    "risk IM/MM parameters",
    "risk action capacity",
    "risk before financial knowledge frontier",
    "risk carry ladder is not the current financial snapshot",
    "risk collateral factor",
    "risk collateral schedule",
    "risk collateral tier bounds",
    "risk commitment identity/charges",
    "risk commitment operation identity",
    "risk commitment physical account mismatch",
    "risk credit terms",
    "risk factor band identity/target/tolerance",
    "risk factor derivative",
    "risk factor dimensions/derivatives/time",
    "risk factor timestamps",
    "risk factor unit/dimensions",
    "risk frame dimensions",
    "risk joint scenario frontier/numeraire/collateral",
    "risk liquidity horizons",
    "risk numeraire derivative",
    "risk obligation identity/count/knowledge",
    "risk packet knowledge binding",
    "risk packet missing source vintage",
    "risk packet uses future financial facts",
    "risk price/timestamps",
    "risk profile identity/timestamps",
    "risk scenario dimensions",
    "risk scenario knowledge frontier",
    "risk scenario numeraire",
    "risk schema version",
    "risk source obligations exceed recognized liability",
    "risk update identity/revision/numeraire",
    "risk update requires current fixed-state contract",
    "scheduled external command overlaps package namespace",
    "settlement basis/quantity",
    "settlement before product definition",
    "settlement fixing/calendar/lifecycle contract",
    "settlement payment amount/availability",
    "source execution cannot assign a native order reserve",
    "split protection exceeds command batch capacity",
    "spot fill",
    "spot protection is long-only; use a position instrument",
    "spot protection with base-denominated fees requires net-acquired protection contract",
    "stale bar liquidity",
    "stale borrow rate",
    "stale displayed liquidity",
    "stale order alias",
    "stale order handle",
    "stale order risk index",
    "stale prepared order",
    "stale qualified queue print",
    "status before product definition",
    "trade lots must be positive",
    "trade precedes queue eligibility",
    "transfer amount outside pending claim",
    "transfer claim",
    "transfer claim owner lookup required",
    "transfer claim requires its declared destination",
    "transfer request",
    "trigger symbol binding",
    "unavailable completion factor",
    "unavailable order risk completion",
    "unbound financial report",
    "unbound order report",
    "unbound order symbol",
    "undispatched order receipt",
    "unexpected order risk envelope mask",
    "unknown account report",
    "unknown algorithm",
    "unknown atomic package",
    "unknown business response",
    "unknown business response command",
    "unknown cause",
    "unknown corrected settlement",
    "unknown definition symbol",
    "unknown financial package",
    "unknown funding payment",
    "unknown income claim",
    "unknown liquidity symbol",
    "unknown order",
    "unknown order report",
    "unknown package",
    "unknown package claim",
    "unknown package financial node",
    "unknown package redemption",
    "unknown package transfer",
    "unknown pending transfer",
    "unknown product settlement",
    "unknown queue order",
    "unknown redemption",
    "unknown transfer claim",
    "unknown valuation source",
    "unqualified settlement phase in funding history",
    "unsubmitted order command arrival",
    "unsubmitted package financial event",
    "unsupported carry action",
    "unsupported committed order-risk observation contract",
    "unsupported currency/account/product plan change; requires Q121-06",
    "unsupported economic identity change; requires Q121-06 migration",
    "unsupported order financial operation",
    "unsupported order risk packet operation",
    "unsupported package financial action",
    "unsupported package financial operation or scope",
    "unsupported product/multiplier/settlement/price-domain change; requires Q121-06",
    "unsupported quote-budget definition revalidation; use explicit CancelAll policy",
    "unsupported risk commitment operation; lifecycle authority required",
    "valuation before committed knowledge frontier",
    "valuation dimensions/profile",
    "valuation price",
    "working order has no positive leaves",
    "working order violates revised size/price bounds",
    "working-order correction requires qualified reserve/action reconciliation",
    "zero quote after rounding",
    "zero rounded notional",
)

DIRECT_LITERAL_COUNTS = (
    ("rust/crates/quantbt-engine/src/account/carry/borrowing.rs", 4),
    ("rust/crates/quantbt-engine/src/account/carry/financial.rs", 1),
    ("rust/crates/quantbt-engine/src/account/carry/fx.rs", 4),
    ("rust/crates/quantbt-engine/src/account/carry/income.rs", 15),
    ("rust/crates/quantbt-engine/src/account/carry/math.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/observations.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/account_feedback.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/orders/admission.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/algorithm_guards.rs", 5),
    ("rust/crates/quantbt-engine/src/account/carry/orders/algorithm_reports.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/algorithms.rs", 12),
    ("rust/crates/quantbt-engine/src/account/carry/orders/business.rs", 12),
    ("rust/crates/quantbt-engine/src/account/carry/orders/control.rs", 17),
    ("rust/crates/quantbt-engine/src/account/carry/orders/depth_fills.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/effective_rules.rs", 9),
    ("rust/crates/quantbt-engine/src/account/carry/orders/emission.rs", 1),
    ("rust/crates/quantbt-engine/src/account/carry/orders/fills.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/financial.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/liquidity.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/orders/matching.rs", 4),
    ("rust/crates/quantbt-engine/src/account/carry/orders/metadata.rs", 9),
    ("rust/crates/quantbt-engine/src/account/carry/orders/observed.rs", 9),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/adverse.rs", 4),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_helpers.rs", 7),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic.rs", 5),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs", 16),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/hedge.rs", 5),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/lifecycle.rs", 13),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/runtime.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/sync.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/trade.rs", 6),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/validation.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/quantities.rs", 1),
    ("rust/crates/quantbt-engine/src/account/carry/orders/reports.rs", 17),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk.rs", 4),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/completion.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/observations.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/price.rs", 4),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/request.rs", 1),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/witness.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/scheduling.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/runtime.rs", 17),
    ("rust/crates/quantbt-engine/src/account/carry/transfers.rs", 9),
    ("rust/crates/quantbt-engine/src/account/carry/types.rs", 1),
    ("rust/crates/quantbt-engine/src/account/native_currency/fees.rs", 1),
    ("rust/crates/quantbt-engine/src/account/native_currency/history.rs", 3),
    ("rust/crates/quantbt-engine/src/account/native_currency/observations.rs", 3),
    ("rust/crates/quantbt-engine/src/account/native_currency/observed_view.rs", 2),
    ("rust/crates/quantbt-engine/src/account/native_currency/operations.rs", 14),
    ("rust/crates/quantbt-engine/src/account/native_currency/product_operations.rs", 2),
    ("rust/crates/quantbt-engine/src/account/native_currency/replay.rs", 3),
    ("rust/crates/quantbt-engine/src/account/native_currency/transaction.rs", 9),
    ("rust/crates/quantbt-engine/src/account/native_currency/types.rs", 2),
    ("rust/crates/quantbt-engine/src/account/native_currency/valuation.rs", 5),
    ("rust/crates/quantbt-engine/src/account/products/lifecycle.rs", 9),
    ("rust/crates/quantbt-engine/src/account/products/residual.rs", 3),
    ("rust/crates/quantbt-engine/src/account/products/risk.rs", 9),
    ("rust/crates/quantbt-engine/src/account/products/settlement.rs", 9),
    ("rust/crates/quantbt-engine/src/account/risk/assessment.rs", 1),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/execution.rs", 7),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/protection.rs", 4),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/references.rs", 5),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/reports.rs", 7),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/state.rs", 4),
    ("rust/crates/quantbt-engine/src/orders/budget_v1.rs", 13),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/business.rs", 2),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs", 2),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/financial.rs", 9),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/package_output.rs", 1),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/state.rs", 2),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/submission.rs", 9),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs", 2),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/events.rs", 1),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue.rs", 2),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/qualified.rs", 1),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/trade.rs", 1),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/frame_delta.rs", 5),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/math.rs", 4),
    ("rust/crates/quantbt-engine/src/orders/packages_v1/types.rs", 4),
    ("rust/crates/quantbt-engine/src/orders/received_v1.rs", 4),
    ("rust/crates/quantbt-engine/src/orders/received_valuation.rs", 1),
)
HELPER_LITERAL_COUNTS = (
    ("rust/crates/quantbt-engine/src/account/carry/orders/observed/binding.rs", 14),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/adverse.rs", 5),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_helpers.rs", 25),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic.rs", 9),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs", 17),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/hedge.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/lifecycle.rs", 5),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/runtime.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/trade.rs", 9),
    ("rust/crates/quantbt-engine/src/account/carry/orders/packages/validation.rs", 22),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/completion.rs", 2),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/observations.rs", 3),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/pending.rs", 10),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/policy.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/price.rs", 11),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/request.rs", 8),
    ("rust/crates/quantbt-engine/src/account/carry/orders/risk/witness.rs", 4),
    ("rust/crates/quantbt-engine/src/account/risk/envelope.rs", 1),
    ("rust/crates/quantbt-engine/src/account/risk/liquidity.rs", 1),
    ("rust/crates/quantbt-engine/src/account/risk/validation.rs", 26),
    ("rust/crates/quantbt-engine/src/orders/algorithms_v1/validation.rs", 19),
    ("rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs", 19),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/book.rs", 10),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/events.rs", 14),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/mod.rs", 2),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue.rs", 11),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/cursor.rs", 1),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/qualified.rs", 3),
    ("rust/crates/quantbt-engine/src/orders/liquidity_v1/queue/trade.rs", 5),
)

# Slashes are literal characters inside EACH tuple member, not alternatives.
NUMERIC_ERROR_FIELDS = (
    ("NUMERIC_OVERFLOW", ("intermediate", "count", "value", "comparison",)),
    ("NUMERIC_PRECISION", ("value", "common_lot",)),
    ("NONFINITE_NUMBER", ("value", "comparison",)),
    ("INVALID_NUMBER", ("value", "product factors", "product lattice", "product ratio",)),
    ("INVALID_NUMERIC_POLICY", ("RoundingMode", "QuantityUnit", "PriceDomain", "PricePurpose", "bounds", "BudgetMode", "FeeCurrencyRole",)),
    ("OFF_GRID", ("value",)),
    ("INVALID_QUANTUM", ("step",)),
    ("UNIT_MISMATCH", ("quantity", "tolerance",)),
    ("INVALID_LOTS", ("steps", "steps/ratios",)),
    ("PRICE_DOMAIN", ("price",)),
    ("RATE_DOMAIN", ("rate",)),
    ("INVALID_BUDGET", ("budget/price/rate",)),
    ("UNSUPPORTED_BUDGET", ("fee_role",)),
    ("INVALID_IDENTITY", ("currency", "unit",)),
    ("INVALID_TOLERANCE", ("absolute", "relative",)),
)
NUMERIC_ERROR_PAIRS = tuple(sorted(
    (code, field) for code, fields in NUMERIC_ERROR_FIELDS for field in fields))
NUMERIC_CONTRACT_PAIRS = tuple(
    pair for pair in NUMERIC_ERROR_PAIRS if pair[0] != "NUMERIC_OVERFLOW")
ARGUMENT_ENCLOSURE = frozenset(INVALID_INPUT_LITERALS) | frozenset(
    text for pair in NUMERIC_ERROR_PAIRS for text in pair)

EXPECTED_METADATA = (
    ("rust/crates/quantbt-engine/Cargo.toml", b"""[package]
name = "quantbt-engine"
version = "0.5.0"
edition.workspace = true
license.workspace = true
repository.workspace = true
publish = false

[features]
runtime-profiling = []

[dependencies]
quantbt-domain = { path = "../quantbt-domain" }

[lints]
workspace = true
"""),
    ("rust/crates/quantbt-domain/Cargo.toml", b"""[package]
name = "quantbt-domain"
version = "0.5.0"
edition.workspace = true
license.workspace = true
repository.workspace = true
publish = false

[lints]
workspace = true
"""),
)
BUILD_SCRIPT_PATHS = (
    "rust/crates/quantbt-engine/build.rs",
    "rust/crates/quantbt-domain/build.rs",
)

# (relative path, constructor line, variant, role, canonical argument tokens)
_RISK_PRICE_PATTERN = (
    "UNBOUNDED_SELL_RISK_PRICE", "empty order risk execution price domain",
    "SELL risk repricing requires fixed-lot demand", "SELL risk repricing with dynamic fee tiers unsupported",
    "SELL risk repricing requires a price-invariant lot lattice", "SELL risk completion quantity changes with price",
    "SELL risk repricing with price-dependent third-currency fees unsupported",
    "linear fee witness requires configured gross risk", "linear fee witness requires linear unit quote collateral",
    "SELL risk repricing cannot prove net-proceeds monotonicity", "SELL risk repricing requires quote collateral policy",
    "SELL risk repricing with discontinuous collateral tiers unsupported",
    "SELL scenario risk repricing requires linear unit collateral",
    "SELL scenario risk repricing with cash FX/haircut shocks unsupported",
)
NONLITERAL_WITNESSES = (
    (ENGINE + "account/native_currency/types.rs", 15, "InvalidInput", "declaration", ("& ' static str",)),
    (ENGINE + "account/native_currency/types.rs", 17, "NumericContract", "declaration",
     ("& ' static str", "& ' static str")),
    (ENGINE + "account/native_currency/types.rs", 44, "NumericContract", "numeric_conversion",
     ("error . code", "error . field")),
    (ENGINE + "account/risk/validation.rs", 360, "InvalidInput", "forward", ("message",)),
    (ENGINE + "account/carry/orders/packages/mod.rs", 45, "InvalidInput", "forward", ("reason",)),
    (ENGINE + "account/carry/orders/observed/binding.rs", 206, "InvalidInput", "forward", ("message",)),
    (ENGINE + "account/carry/orders/risk.rs", 296, "InvalidInput", "forward", ("message",)),
    (ENGINE + "orders/liquidity_v1/mod.rs", 32, "InvalidInput", "forward", ("reason",)),
    (ENGINE + "orders/execution_v1/effective_rules.rs", 361, "InvalidInput", "forward", ("reason",)),
    (ENGINE + "orders/algorithms_v1/validation.rs", 43, "InvalidInput", "forward", ("text",)),
    (ENGINE + "account/carry/orders/packages/atomic_helpers.rs", 15, "InvalidInput", "pattern", ("reason",)),
    (ENGINE + "account/carry/orders/depth_fills.rs", 318, "InvalidInput", "pattern", ("reason",)),
    (ENGINE + "account/carry/orders/admission.rs", 110, "InvalidInput", "pattern", ("message",)),
    (ENGINE + "account/carry/orders/fills.rs", 149, "InvalidInput", "pattern", ("reason",)),
    (ENGINE + "account/carry/orders/liquidity.rs", 220, "InvalidInput", "pattern", ("_",)),
    (ENGINE + "orders/execution_v1/effective_rules.rs", 319, "InvalidInput", "pattern", ("reason",)),
    (ENGINE + "orders/execution_v1/effective_rules.rs", 318, "NumericContract", "pattern", ('"OFF_GRID"', "_")),
    (ENGINE + "account/carry/orders/packages/hedge.rs", 56, "InvalidInput", "pattern",
     ('"received valuation numerical uncertainty" | "incomplete received economic projection"',)),
    (ENGINE + "account/carry/orders/risk/price.rs", 10, "InvalidInput", "pattern",
     (" | ".join('"'+value+'"' for value in _RISK_PRICE_PATTERN),)),
)
FORWARDER_CALL_TOTALS = (
    ("account/risk", 28), ("carry/orders/packages", 97),
    ("carry/orders/observed", 14), ("carry/orders/risk", 54),
    ("orders/liquidity_v1", 46), ("orders/execution_v1/effective_rules", 19),
    ("orders/algorithms_v1/validation.bad", 19),
)


class Unknown(ValueError):
    """Unproved provenance, not a financial-domain exception."""


def _need(condition, reason):
    if not condition:
        raise Unknown(reason)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def roster_candidate(path):
    parts = Path(path).parts
    return bool(parts) and str(path).endswith(".rs") and not any("test" in part for part in parts)


def canonical_roster_bytes(pins):
    return "".join(digest + "  " + path + "\n" for path, digest in sorted(pins)).encode("ascii")


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    line: int


_IDENT = re.compile(r"(?:r#)?[A-Za-z_][A-Za-z_0-9]*")
_RAW = re.compile(r'(br|cr|r)(#{0,255})"')
_CHAR = re.compile(r"'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|[\s\S])|[^'\\])'")
_MULTI = ("::", "=>", "->", "==", "!=", "<=", ">=", "&&", "||", "+=", "-=")


def _tokens(text):
    """Small lexical guard, not a Rust compiler; unknown producer forms HOLD."""
    result, index, line = [], 0, 1
    while index < len(text):
        start, at, kind = index, line, None
        if text[index].isspace():
            index += 1
            while index < len(text) and text[index].isspace():
                index += 1
        elif text.startswith("//", index):
            end = text.find("\n", index + 2)
            index = len(text) if end < 0 else end + 1
        elif text.startswith("/*", index):
            depth, index = 1, index + 2
            while index < len(text) and depth:
                if text.startswith("/*", index):
                    depth, index = depth + 1, index + 2
                elif text.startswith("*/", index):
                    depth, index = depth - 1, index + 2
                else:
                    index += 1
            _need(depth == 0, "UNRECOGNIZED_RUST_COMMENT")
        else:
            raw = _RAW.match(text, index)
            char_at = index + 1 if text.startswith("b'", index) else index
            char = _CHAR.match(text, char_at)
            if raw:
                close = '"' + raw[2]
                end = text.find(close, raw.end())
                _need(end >= 0, "UNRECOGNIZED_RUST_RAW_STRING")
                index, kind = end + len(close), "raw_string"
            elif char:
                index, kind = char.end(), "char"
            elif text[index] == '"' or text[index:index+2] in ('b"', 'c"'):
                index += 1 if text[index] == '"' else 2
                while index < len(text):
                    if text[index] == "\\":
                        index += 2
                    elif text[index] == '"':
                        index += 1
                        break
                    else:
                        index += 1
                else:
                    raise Unknown("UNRECOGNIZED_RUST_STRING")
                _need(index <= len(text), "UNRECOGNIZED_RUST_STRING")
                kind = "string" if text[start] == '"' else "byte_or_c_string"
            else:
                ident = _IDENT.match(text, index)
                if ident:
                    index, kind = ident.end(), "ident"
                else:
                    symbol = next((value for value in _MULTI if text.startswith(value, index)), None)
                    index += len(symbol) if symbol else 1
                    kind = "punct"
        if kind:
            result.append(Token(kind, text[start:index], at))
        line += text[start:index].count("\n")
    return tuple(result)


def _canon(tokens):
    return " ".join(token.text for token in tokens)


def _literal(tokens):
    if len(tokens) != 1 or tokens[0].kind != "string":
        return None
    body = tokens[0].text[1:-1]
    return body if body.isascii() and "\\" not in body else None


def _arguments(tokens, opening):
    closing = {"(": ")", "[": "]", "{": "}"}
    _need(opening < len(tokens) and tokens[opening].text in closing, "UNRECOGNIZED_RUST_GROUP")
    stack, arguments, start = [closing[tokens[opening].text]], [], opening + 1
    for index in range(opening + 1, len(tokens)):
        value = tokens[index].text
        if value in closing:
            stack.append(closing[value])
        elif value in (")", "]", "}"):
            _need(stack and value == stack[-1], "UNRECOGNIZED_RUST_GROUP")
            stack.pop()
            if not stack:
                if index > start:
                    arguments.append(tokens[start:index])
                return tuple(arguments), index
        elif value == "," and len(stack) == 1:
            arguments.append(tokens[start:index])
            start = index + 1
    raise Unknown("UNRECOGNIZED_RUST_GROUP")


def _call_open(tokens, index):
    if index + 1 < len(tokens) and tokens[index+1].text == "(":
        return index + 1
    if index + 2 < len(tokens) and tokens[index+1].text == "::" and tokens[index+2].text == "<":
        depth = 1
        for end in range(index + 3, len(tokens)):
            if tokens[end].text == "<":
                depth += 1
            elif tokens[end].text == ">":
                depth -= 1
                if depth == 0:
                    _need(end + 1 < len(tokens) and tokens[end+1].text == "(", "UNRECOGNIZED_HELPER_REFERENCE")
                    return end + 1
    return None


def _test_modules(tokens):
    intervals = []
    prefix = ("#", "[", "cfg", "(", "test", ")", "]", "mod")
    for index in range(len(tokens) - len(prefix) - 1):
        if tuple(token.text for token in tokens[index:index+len(prefix)]) == prefix:
            opening = index + len(prefix) + 1
            if tokens[opening].text == "{":
                _, end = _arguments(tokens, opening)
                intervals.append((opening, end))
    return tuple(intervals)


def _in_test(index, intervals):
    return any(start < index < end for start, end in intervals)


def _constructor_census(token_map):
    witnesses = {(path, line, variant): (role, args)
                 for path, line, variant, role, args in NONLITERAL_WITNESSES}
    seen, values, direct, helpers = set(), set(), Counter(), Counter()
    for path, tokens in token_map.items():
        for index, token in enumerate(tokens):
            if token.kind != "ident":
                continue
            if token.text in ("InvalidInput", "NumericContract"):
                opening = _call_open(tokens, index)
                _need(opening is not None, "UNRECOGNIZED_CONSTRUCTOR_REFERENCE")
                args, _ = _arguments(tokens, opening)
                site = (path, token.line, token.text)
                if site in witnesses:
                    _need(tuple(_canon(arg) for arg in args) == witnesses[site][1],
                          "SEMANTIC_WITNESS_ARGUMENT_MISMATCH")
                    seen.add(site)
                    continue
                value = _literal(args[0]) if len(args) == 1 else None
                _need(token.text == "InvalidInput" and value is not None,
                      "UNRECOGNIZED_PARAMETERIZED_CONSTRUCTOR")
                values.add(value)
                direct[path] += 1
            elif token.text in ("invalid", "bad"):
                opening = _call_open(tokens, index)
                if opening is None:
                    continue
                args, _ = _arguments(tokens, opening)
                value = _literal(args[0]) if len(args) == 1 else None
                _need(value is not None, "NONLITERAL_OR_UNRECOGNIZED_HELPER_CALL")
                helpers[path] += 1
                values.add(value)
    _need(seen == set(witnesses), "SEMANTIC_WITNESS_SITE_MISMATCH")
    _need(dict(direct) == dict(DIRECT_LITERAL_COUNTS), "DIRECT_CONSTRUCTOR_CENSUS_MISMATCH")
    _need(dict(helpers) == dict(HELPER_LITERAL_COUNTS), "HELPER_CALL_CENSUS_MISMATCH")
    _need(values == set(INVALID_INPUT_LITERALS), "INVALID_INPUT_LITERAL_TABLE_MISMATCH")
    return dict(direct=sum(direct.values()), helper=sum(helpers.values()), distinct=len(values))


def _numeric_census(tokens):
    intervals = _test_modules(tokens)
    _need(len(intervals) == 1, "NUMERIC_TEST_SCOPE_UNPROVED")
    fields, calls, pairs, struct_sites = set(), 0, set(), set()
    for index, token in enumerate(tokens):
        if token.text == "NumericError" and index + 1 < len(tokens) and tokens[index+1].text == "{":
            if token.line == 26:
                _need(index > 0 and tokens[index-1].text == "->", "NUMERIC_FACTORY_RETURN_TYPE_MISMATCH")
                continue
            _need(token.line in (11, 16, 22, 27), "UNRECOGNIZED_NUMERIC_ERROR_PRODUCER")
            struct_sites.add(token.line)
            if token.line == 27:
                body, _ = _arguments(tokens, index + 1)
                _need(tuple(_canon(part) for part in body) == ("code", "field"),
                      "NUMERIC_ERROR_FACTORY_MISMATCH")
        if _in_test(index, intervals) or token.kind != "ident":
            continue
        if token.text not in ("identifier", "error") or index + 1 >= len(tokens) or tokens[index+1].text != "(":
            continue
        if index and tokens[index-1].text == "fn":
            continue
        args, _ = _arguments(tokens, index + 1)
        _need(len(args) == 2, "NUMERIC_ARGUMENT_ARITY_UNPROVED")
        if token.text == "identifier":
            field = _literal(args[1])
            _need(field in ("currency", "unit") and token.line in (777, 805),
                  "IDENTIFIER_STATIC_FIELD_UNPROVED")
            fields.add(field)
    _need(fields == {"currency", "unit"} and struct_sites == {11, 16, 22, 27},
          "NUMERIC_FACTORY_OR_IDENTIFIER_CENSUS_MISMATCH")
    branch = "if exponent . starts_with ( '-' ) { \"NUMERIC_PRECISION\" } else { \"NUMERIC_OVERFLOW\" }"
    for index, token in enumerate(tokens):
        if token.kind != "ident" or token.text != "error" or _in_test(index, intervals):
            continue
        if index + 1 >= len(tokens) or tokens[index+1].text != "(" or index and tokens[index-1].text == "fn":
            continue
        args, _ = _arguments(tokens, index + 1)
        _need(len(args) == 2, "NUMERIC_ARGUMENT_ARITY_UNPROVED")
        calls += 1
        code, field = _literal(args[0]), _literal(args[1])
        if code is not None and field is not None:
            pairs.add((code, field))
        elif token.line == 165:
            _need(_canon(args[0]) == branch and field == "value", "NUMERIC_LITERAL_BRANCH_UNPROVED")
            pairs.update((code, "value") for code in ("NUMERIC_PRECISION", "NUMERIC_OVERFLOW"))
        elif token.line == 759:
            _need(code == "INVALID_IDENTITY" and _canon(args[1]) == "field",
                  "IDENTIFIER_FORWARDING_UNPROVED")
            pairs.update((code, field) for field in fields)
        else:
            raise Unknown("UNRECOGNIZED_NUMERIC_ARGUMENT_PRODUCER")
    _need(calls == 40 and pairs == set(NUMERIC_ERROR_PAIRS), "NUMERIC_PAIR_CENSUS_MISMATCH")
    return dict(factory_calls=calls, pairs=len(pairs), contract_pairs=len(NUMERIC_CONTRACT_PAIRS))


def _generation_gate(token_map):
    forbidden = {"unsafe", "leak", "transmute", "transmute_copy", "from_raw",
                 "from_raw_parts", "from_raw_parts_mut", "from_utf8_unchecked",
                 "from_utf8_unchecked_mut", "type_name", "type_name_of_val"}
    macros = {"include", "include_str", "include_bytes", "concat", "concat_bytes",
              "stringify", "env", "option_env"}
    included, identity = 0, 0
    for path, tokens in token_map.items():
        intervals = _test_modules(tokens)
        for index, token in enumerate(tokens):
            if index >= 2 and tokens[index-2].text == "." and tokens[index-1].text in ("code", "field"):
                _need(token.text not in ("=", "+=", "-="), "NUMERIC_ERROR_FIELD_MUTATION")
            if token.kind != "ident":
                continue
            _need(token.text not in forbidden, "UNRECOGNIZED_DYNAMIC_STATIC_STRING_SOURCE")
            if token.text == "NumericError" and index + 1 < len(tokens) and tokens[index+1].text == "{":
                is_return = token.line == 26 and index > 0 and tokens[index-1].text == "->"
                _need(path == QUANTITY and (token.line in (11, 16, 22, 27) or is_return),
                      "EXTERNAL_NUMERIC_ERROR_PRODUCER")
            if token.text == "macro_rules":
                _need(path == ENGINE + "orders/lifecycle_v1/types.rs" and token.line == 4,
                      "UNRECOGNIZED_LOCAL_MACRO")
                _need(tuple(item.text for item in tokens[index+1:index+4]) == ("!", "identity", "{"),
                      "IDENTITY_MACRO_WITNESS_MISMATCH")
                _, end = _arguments(tokens, index + 3)
                _need(not any(item.text in ("FinancialErrorV1", "InvalidInput", "NumericContract", "NumericError")
                              for item in tokens[index+3:end]), "IDENTITY_MACRO_ERROR_PAYLOAD")
                identity += 1
            if token.text in macros and index + 1 < len(tokens) and tokens[index+1].text == "!":
                _need(token.text == "include_str" and path == QUANTITY and token.line == 840
                      and _in_test(index, intervals), "UNRECOGNIZED_STATIC_STRING_MACRO")
                args, _ = _arguments(tokens, index + 2)
                _need(len(args) == 1 and _literal(args[0]) == "../tests/fixtures/q121_numeric_v1.tsv",
                      "TEST_INCLUDE_WITNESS_MISMATCH")
                included += 1
    _need(identity == 1 and included == 1, "MACRO_WITNESS_CENSUS_MISMATCH")


def _unknown(reason):
    return dict(schema=SCHEMA, status="UNKNOWN", fixed_path_only=True, source_closed=False,
                unproved=[reason], account_status="FAIL_FOR_EVERY_FINANCIAL_EXCEPTION",
                unexpected_error="UNCERTIFIED", native_execution="NOT_AUTHORIZED")


def validate_snapshot(sources, *, metadata, build_scripts):
    """Qualify only the pinned fixed-path semantic witness, never a new source."""
    try:
        _need(type(sources) is dict and set(sources) == {path for path, _ in SOURCE_PINS},
              "SOURCE_ROSTER_MISMATCH")
        _need(type(metadata) is dict and all(type(raw) is bytes for raw in metadata.values())
              and metadata == dict(EXPECTED_METADATA), "CARGO_METADATA_MISMATCH")
        _need(type(build_scripts) is tuple and not build_scripts, "BUILD_SCRIPT_GATE_UNPROVED")
        actual_pins = []
        for path, expected in SOURCE_PINS:
            raw = sources[path]
            _need(type(raw) is bytes and _sha(raw) == expected, "SOURCE_PIN_MISMATCH")
            actual_pins.append((path, expected))
        _need(_sha(canonical_roster_bytes(actual_pins)) == SOURCE_ROSTER_SHA256,
              "CANONICAL_ROSTER_CHECKSUM_MISMATCH")
        _need(dict(SOURCE_PINS)[QUANTITY] == QUANTITY_CONTRACT_SHA256, "QUANTITY_REFERENCE_PIN_MISMATCH")
        token_map = {path: _tokens(raw.decode("utf-8-sig")) for path, raw in sources.items()}
        _generation_gate(token_map)
        constructors = _constructor_census(token_map)
        numeric = _numeric_census(token_map[QUANTITY])
        _need(len(INVALID_INPUT_LITERALS) == 637 and len(set(INVALID_INPUT_LITERALS)) == 637
              and max(map(len, INVALID_INPUT_LITERALS)) == 107
              and all(value.isascii() and "\\" not in value and '"' not in value
                      for value in INVALID_INPUT_LITERALS), "FINITE_LITERAL_MAXIMUM_UNPROVED")
        _need(len(NUMERIC_ERROR_PAIRS) == 33 and len(NUMERIC_CONTRACT_PAIRS) == 29
              and max(68 + len(code) + len(field) for code, field in NUMERIC_CONTRACT_PAIRS) == 105,
              "FINITE_NUMERIC_MAXIMUM_UNPROVED")
        literal_hash = _sha(json.dumps(INVALID_INPUT_LITERALS, ensure_ascii=True,
                                      separators=(",", ":")).encode("ascii"))
        pair_hash = _sha(json.dumps(NUMERIC_ERROR_PAIRS, ensure_ascii=True,
                                   separators=(",", ":")).encode("ascii"))
        return dict(schema=SCHEMA, scope=SCOPE, status="QUALIFIED_FIXED_PATH_ERROR_PROVENANCE",
            fixed_path_only=True, source_closed=True, reachable_whitelist=False, unproved=[],
            source_roster_sha256=SOURCE_ROSTER_SHA256, source_file_count=len(SOURCE_PINS),
            metadata_pins={path: _sha(raw) for path, raw in EXPECTED_METADATA}, build_scripts=[],
            invalid_input_literal_sha256=literal_hash, numeric_pair_sha256=pair_hash,
            constructors=constructors, numeric=numeric,
            max_message_bytes=dict(argument_free=70, invalid_input=168, numeric_contract=105, all=168),
            account_status="FAIL_FOR_EVERY_FINANCIAL_EXCEPTION", unexpected_error="UNCERTIFIED",
            external_obligations=["FIXED_REQUEST_AND_WHEEL_BINDING", "TRACEBACK_BINDING",
                                  "TOTAL_HEADER_ARCHIVE_AND_FINANCIAL_JSON_BOUNDS"],
            native_execution="NOT_AUTHORIZED")
    except (Unknown, UnicodeError, KeyError, TypeError, ValueError, IndexError) as error:
        reason = str(error) if type(error) is Unknown else "UNRECOGNIZED_SOURCE:" + type(error).__name__
        return _unknown(reason)


def _read_regular(path):
    _need(not path.is_symlink(), "SOURCE_SYMLINK")
    _need(stat.S_ISREG(path.lstat().st_mode), "NONREGULAR_SOURCE")
    with path.open("rb") as stream:
        _need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "NONREGULAR_SOURCE")
        return stream.read()


def read_snapshot(root):
    """Read only public source/metadata; no subprocesses or financial imports."""
    root = Path(root)
    _need(root.is_absolute() and not root.is_symlink(), "SOURCE_ROOT_UNBOUND")
    paths = []
    for relative in SOURCE_ROOTS:
        directory = root / relative
        _need(directory.is_dir() and not directory.is_symlink(), "SOURCE_DIRECTORY_UNBOUND")
        for parent, directories, files in os.walk(directory, followlinks=False):
            retained = []
            for name in sorted(directories):
                if "test" in name:
                    continue
                child = Path(parent) / name
                _need(not child.is_symlink(), "SOURCE_DIRECTORY_SYMLINK")
                retained.append(name)
            directories[:] = retained
            for name in sorted(files):
                path = (Path(parent) / name).relative_to(root).as_posix()
                if roster_candidate(path):
                    paths.append(path)
    _need(tuple(sorted(paths)) == tuple(path for path, _ in SOURCE_PINS), "SOURCE_ROSTER_MISMATCH")
    sources = {path: _read_regular(root / path) for path in sorted(paths)}
    metadata = {path: _read_regular(root / path) for path, _ in EXPECTED_METADATA}
    build_scripts = tuple(path for path in BUILD_SCRIPT_PATHS
                          if (root / path).exists() or (root / path).is_symlink())
    return sources, metadata, build_scripts


def qualify(root):
    try:
        sources, metadata, build_scripts = read_snapshot(root)
        return validate_snapshot(sources, metadata=metadata, build_scripts=build_scripts)
    except (Unknown, OSError, UnicodeError, ValueError) as error:
        reason = str(error) if type(error) is Unknown else "SOURCE_UNAVAILABLE:" + type(error).__name__
        return _unknown(reason)

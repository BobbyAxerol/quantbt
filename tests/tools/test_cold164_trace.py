"""Synthetic-only U10 projection tests; no native, QuantBT or saved blob dependency."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
import unittest

from tools.q121_runtime.cold164.trace import (
    MAX_REPORTS, SCOPE, TRIANGLE_REQUEST_SHA256, TraceFormatError,
    TraceProjection, compare_triangle_packet, compare_triangle_trace,
    project_triangle_packet, triangle_expected_trace,
)


def synthetic_packet():
    # Independent mock reports: accepted/fill pairs, not a read of saved output.
    rows = (
        (1, 100000, 1, 100000, 1, 0, 0, 0, 2, 2, 2, 0),
        (2, 100000, 1, 100000, 1, 2, 0, 0, 5, 5, 5, 1000000),
        (3, 200000, 2, 200000, 1, 0, 1, 0, 5, 5, 5, 0),
        (4, 200000, 2, 200000, 1, 4, 1, 0, 15, 15, 15, 1980000),
        (5, 300000, 3, 300000, 1, 0, 2, 0, 15, 15, 15, 0),
        (6, 300000, 3, 300000, 1, 6, 2, 0, 25, 25, 25, 980100),
    )
    return {"id": "triangle", "family": "triangular", "request_sha256": TRIANGLE_REQUEST_SHA256,
        "orders": {
            "report_ids": [value for row in rows for value in row[:6]],
            "report_keys": [value for row in rows for value in row[6:8]],
            "report_times": [value for row in rows for value in row[8:11]],
            "report_fill_delta_lots": [row[11] for row in rows],
        }}


def select_rows(packet, rows):
    orders = packet["orders"]
    widths = {"report_ids": 6, "report_keys": 2, "report_times": 3,
              "report_fill_delta_lots": 1}
    for name, width in widths.items():
        old = orders[name]
        orders[name] = [value for row in rows for value in old[row * width:(row + 1) * width]]


class ColdTriangleTraceTests(unittest.TestCase):
    def test_literal_input_expectation_is_gross_lots_not_terminal_output(self):
        expected = triangle_expected_trace()
        self.assertEqual([e.clock for e in expected], [(5, 5, 5), (15, 15, 15), (25, 25, 25)])
        self.assertEqual([e.fill_delta_lots for e in expected], [1000000, 1980000, 980100])
        self.assertEqual([e.side for e in expected], [-1, -1, 1])
        self.assertEqual([e.order_id for e in expected], [100000, 200000, 300000])

    def test_matching_synthetic_projection_retains_report_rows_and_limits(self):
        projection = project_triangle_packet(synthetic_packet())
        result = compare_triangle_trace(projection)
        self.assertEqual(projection.report_rows, 6)
        self.assertEqual([e.source_row for e in projection.events], [1, 3, 5])
        self.assertEqual([e.report_id for e in projection.events], [2, 4, 6])
        self.assertEqual(result.status, "MATCH_LIMITED_PROJECTION")
        self.assertEqual(result.scope, SCOPE)
        self.assertIsNone(result.first_divergence)
        self.assertEqual(len(result.matched_prefix), 3)
        self.assertEqual(result.full_trace_status, "NOT_QUALIFIED")
        self.assertIn("report_fill_price_ticks", result.missing_fields)
        self.assertIn("report_fee_currencies", result.missing_fields)
        self.assertIn("report_codes", result.unverified_fields)
        self.assertIn("side", result.unverified_fields)
        self.assertNotIn("side", result.compared_fields)
        self.assertTrue(all(event.side is None for event in projection.events))

    def test_terminal_nav_and_existing_actual_vs_actual_status_are_not_oracles(self):
        packet = synthetic_packet()
        packet.update(actual_nav=-100, expected_nav=-100, first_divergence="prior_status")
        self.assertEqual(compare_triangle_packet(packet).status, "MATCH_LIMITED_PROJECTION")
        packet["orders"]["report_fill_delta_lots"][3] += 1
        self.assertEqual(compare_triangle_packet(packet).status, "DIVERGED_LIMITED_PROJECTION")

    def test_second_fill_plus_one_reports_actual_first_field_clock_units_and_prefix(self):
        packet = synthetic_packet()
        packet["orders"]["report_fill_delta_lots"][3] = 1980001
        result = compare_triangle_packet(packet)
        difference = result.first_divergence
        self.assertEqual(result.status, "DIVERGED_LIMITED_PROJECTION")
        self.assertEqual((difference.event_index, difference.field), (1, "fill_delta_lots"))
        self.assertEqual((difference.expected, difference.actual), (1980000, 1980001))
        self.assertEqual(difference.cause, "field_mismatch")
        self.assertEqual(difference.actual_clock, (15, 15, 15))
        self.assertEqual(difference.expected_clock, (15, 15, 15))
        self.assertEqual(difference.actual_event.source_row, 3)
        self.assertEqual(difference.units, "lot_counts(quantity_quantum=0.0001)")
        self.assertEqual([e.economic_at for e in result.matched_prefix], [5])
        encoded = json.loads(json.dumps(result.to_dict(), allow_nan=False))
        self.assertEqual(encoded["first_divergence"]["actual_event"]["order_id"], 200000)

    def test_each_clock_is_compared_without_sorting_or_normalization(self):
        for column, field in enumerate(("economic_at", "available_at", "received_at")):
            with self.subTest(field=field):
                packet = synthetic_packet()
                packet["orders"]["report_times"][9 + column] = 16
                difference = compare_triangle_packet(packet).first_divergence
                self.assertEqual(difference.field, field)
                self.assertEqual((difference.expected, difference.actual, difference.units), (15, 16, "ns"))

    def test_raw_order_and_instrument_identifiers_are_checked(self):
        for name, offset, field, value in (
            ("report_ids", 19, "order_id", 900000),
            ("report_ids", 20, "task_id", 9),
            ("report_ids", 21, "command_id", 900000),
            ("report_ids", 22, "revision_id", 9),
            ("report_keys", 6, "symbol", 9),
            ("report_keys", 7, "account", 9),
        ):
            with self.subTest(field=field):
                packet = synthetic_packet()
                packet["orders"][name][offset] = value
                difference = compare_triangle_packet(packet).first_divergence
                self.assertEqual(difference.field, field)
                self.assertEqual(difference.actual, value)
                self.assertEqual(difference.units, "identifier")

    def test_negative_nonzero_delta_is_not_filtered_away(self):
        packet = synthetic_packet()
        packet["orders"]["report_fill_delta_lots"][3] = -1980000
        result = compare_triangle_packet(packet)
        self.assertEqual(result.actual_event_count, 3)
        self.assertEqual(result.first_divergence.actual, -1980000)

    def test_missing_middle_event_is_not_repaired_by_row_alignment(self):
        packet = synthetic_packet()
        select_rows(packet, (0, 1, 2, 4, 5))
        result = compare_triangle_packet(packet)
        difference = result.first_divergence
        self.assertEqual((difference.event_index, difference.field, difference.cause), (1, "event", "missing_event"))
        self.assertEqual(difference.expected_clock, (15, 15, 15))
        self.assertEqual(difference.actual_clock, (25, 25, 25))
        self.assertEqual(len(result.matched_prefix), 1)

    def test_missing_tail_reports_absent_actual_event(self):
        packet = synthetic_packet()
        select_rows(packet, (0, 1, 2, 3, 4))
        difference = compare_triangle_packet(packet).first_divergence
        self.assertEqual((difference.event_index, difference.cause), (2, "missing_event"))
        self.assertIsNone(difference.actual)
        self.assertIsNone(difference.actual_clock)

    def test_extra_middle_and_tail_events_are_not_deduplicated(self):
        for rows, index in (((0, 1, 1, 2, 3, 4, 5), 1), ((0, 1, 2, 3, 4, 5, 5), 3)):
            with self.subTest(rows=rows):
                packet = synthetic_packet()
                select_rows(packet, rows)
                result = compare_triangle_packet(packet)
                self.assertEqual(result.actual_event_count, 4)
                self.assertEqual(result.first_divergence.cause, "extra_event")
                self.assertEqual(result.first_divergence.event_index, index)

    def test_reordered_events_keep_original_order_and_report_first_clock_difference(self):
        packet = synthetic_packet()
        select_rows(packet, (0, 1, 2, 5, 4, 3))
        result = compare_triangle_packet(packet)
        difference = result.first_divergence
        self.assertEqual([e.economic_at for e in project_triangle_packet(packet).events], [5, 25, 15])
        self.assertEqual((difference.event_index, difference.cause), (1, "reordered_event"))
        self.assertEqual((difference.field, difference.expected, difference.actual), ("economic_at", 15, 25))
        self.assertEqual(len(result.matched_prefix), 1)

    def test_empty_trace_is_missing_not_success(self):
        packet = synthetic_packet()
        select_rows(packet, ())
        result = compare_triangle_packet(packet)
        self.assertEqual(result.actual_event_count, 0)
        self.assertEqual(result.first_divergence.cause, "missing_event")
        self.assertEqual(result.first_divergence.event_index, 0)

    def test_optional_side_requires_its_validity_and_is_not_inferred(self):
        packet = synthetic_packet()
        packet["orders"]["report_sides"] = [-1, -1, -1, -1, 1, 1]
        self.assertNotIn("side", compare_triangle_packet(packet).compared_fields)
        packet["orders"]["report_sides_valid"] = [True] * 6
        self.assertIn("side", compare_triangle_packet(packet).compared_fields)
        self.assertEqual(compare_triangle_packet(packet).status, "MATCH_LIMITED_PROJECTION")
        packet["orders"]["report_sides"][3] = 1
        difference = compare_triangle_packet(packet).first_divergence
        self.assertEqual((difference.field, difference.expected, difference.actual), ("side", -1, 1))

    def test_explicit_invalid_masks_cannot_be_replaced_with_input_assumptions(self):
        for name, width, bad_index in (("report_ids_valid", 6, 19),
                                        ("report_keys_valid", 2, 6),
                                        ("report_sides_valid", 1, 3)):
            with self.subTest(name=name):
                packet = synthetic_packet()
                packet["orders"]["report_sides"] = [-1, -1, -1, -1, 1, 1]
                packet["orders"][name] = [True] * (6 * width)
                packet["orders"][name][bad_index] = False
                with self.assertRaises(TraceFormatError):
                    project_triangle_packet(packet)

    def test_input_is_not_mutated_and_projection_does_not_alias_lists(self):
        packet = synthetic_packet()
        before = deepcopy(packet)
        projection = project_triangle_packet(packet)
        result = compare_triangle_trace(projection)
        self.assertEqual(packet, before)
        packet["orders"]["report_fill_delta_lots"][1] = 7
        self.assertEqual(projection.events[0].fill_delta_lots, 1000000)
        with self.assertRaises(FrozenInstanceError):
            result.matched_prefix[0].fill_delta_lots = 7

    def test_wrong_request_or_terminal_only_packet_is_rejected(self):
        for key, value in (("id", "other"), ("family", "other"), ("request_sha256", "wrong")):
            with self.subTest(key=key):
                packet = synthetic_packet()
                packet[key] = value
                with self.assertRaises(TraceFormatError):
                    project_triangle_packet(packet)
        with self.assertRaises(TraceFormatError):
            project_triangle_packet({"id": "triangle", "family": "triangular",
                "request_sha256": TRIANGLE_REQUEST_SHA256, "actual_nav": 97.0299})

    def test_malformed_buffers_are_not_silently_zipped_cast_or_truncated(self):
        for name, change in (("report_ids", lambda vector: vector[:-1]),
                             ("report_keys", lambda vector: vector + [0, 0]),
                             ("report_times", lambda vector: "not-an-array"),
                             ("report_fill_delta_lots", lambda vector: [0] * (MAX_REPORTS + 1))):
            with self.subTest(name=name):
                packet = synthetic_packet()
                packet["orders"][name] = change(packet["orders"][name])
                with self.assertRaises(TraceFormatError):
                    project_triangle_packet(packet)
        for value in (True, 1980000.0, "1980000", None, 2**63, -(2**63) - 1):
            with self.subTest(value=value):
                packet = synthetic_packet()
                packet["orders"]["report_fill_delta_lots"][3] = value
                with self.assertRaises(TraceFormatError):
                    project_triangle_packet(packet)

    def test_missing_required_vectors_and_out_of_range_keys_are_rejected(self):
        for name in ("report_ids", "report_keys", "report_times", "report_fill_delta_lots"):
            with self.subTest(name=name):
                packet = synthetic_packet()
                del packet["orders"][name]
                with self.assertRaises(TraceFormatError):
                    project_triangle_packet(packet)
        for name, value in (("report_ids", -1), ("report_keys", 2**32), ("report_times", 2**63)):
            with self.subTest(name=name):
                packet = synthetic_packet()
                packet["orders"][name][0] = value
                with self.assertRaises(TraceFormatError):
                    project_triangle_packet(packet)

    def test_typed_projection_rejects_mutable_or_invalid_events(self):
        expected = triangle_expected_trace()
        with self.assertRaises(TraceFormatError):
            TraceProjection(list(expected), 3, ())
        with self.assertRaises(TraceFormatError):
            TraceProjection(expected, 2, ())
        with self.assertRaises(TraceFormatError):
            TraceProjection((replace(expected[0], side=None), *expected[1:]), 3, ())
        with self.assertRaises(TraceFormatError):
            replace(expected[0], fill_delta_lots=True)
        with self.assertRaises(TraceFormatError):
            replace(expected[0], side=0)
        with self.assertRaises(TraceFormatError):
            compare_triangle_trace(expected)

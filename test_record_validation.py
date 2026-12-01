"""Bounded offline contract and mutation checks; synthetic input only."""

import copy
import io
import json
import logging
import socket
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch

import record_validation as rv


class ContractTests(unittest.TestCase):
    def setUp(self):
        # A process-local tripwire, not a claim of OS network isolation.
        self.network = patch.object(
            socket.socket, "connect", side_effect=AssertionError("NETWORK_USED")
        )
        self.network.start()
        self.addCleanup(self.network.stop)

    def test_example(self):
        self.assertEqual(rv.validate_json(
            '[{"id":"a","active":true},{"id":"","active":false},'
            '{"id":"b","active":"true"}]'
        ), {"accepted": [0], "rejected": [
            {"index": 1, "error": "INVALID_ROW"},
            {"index": 2, "error": "INVALID_ROW"},
        ]})

    def test_invalid_batches_precede_validation(self):
        for source in ("null", "{}", "[", json.dumps([{}] * 51),
                       "true", '"text"', "1", "[NaN]", None):
            with self.subTest(source=source), patch.object(rv, "_make_validator") as make:
                self.assertEqual(rv.validate_json(source), {"error": "INVALID_BATCH"})
                make.assert_not_called()

    def test_empty_and_fifty(self):
        self.assertEqual(rv.validate_json("[]"), {"accepted": [], "rejected": []})
        result = rv.validate_json(json.dumps([{"id": "a", "active": False}] * 50))
        self.assertEqual(result, {"accepted": list(range(50)), "rejected": []})

    def assert_missing_fields_rejected(self):
        self.assertEqual(rv.validate_json('[{}, {"id":"a"}, {"active":true}]'), {
            "accepted": [], "rejected": [
                {"index": i, "error": "INVALID_ROW"} for i in range(3)
            ],
        })

    def test_required_fields(self):
        self.assert_missing_fields_rejected()

    def test_required_removal_mutation_is_killed(self):
        mutated = copy.deepcopy(rv._schema())
        del mutated["required"]
        with patch.object(rv, "_schema", return_value=mutated):
            with self.assertRaises(AssertionError):
                self.assert_missing_fields_rejected()

    def test_row_types_and_extra_fields(self):
        rows = [None, [], True, 3, "x", {"id": "a", "active": 1},
                {"id": 4, "active": True}, {"id": "a", "active": "true"},
                {"id": "a", "active": True, "extra": 1}]
        self.assertEqual(rv.validate_json(json.dumps(rows)), {
            "accepted": [], "rejected": [
                {"index": i, "error": "INVALID_ROW"} for i in range(len(rows))
            ],
        })

    def test_no_sentinel_in_outputs_or_logs(self):
        sentinel = "SYNTHETIC_PRIVATE_SENTINEL"
        output, errors, logs = io.StringIO(), io.StringIO(), io.StringIO()
        handler = logging.StreamHandler(logs)
        logging.getLogger().addHandler(handler)
        try:
            with redirect_stdout(output), redirect_stderr(errors):
                results = [rv.validate_json(sentinel), rv.validate_json(json.dumps([
                    {"id": sentinel, "active": True},
                    {"id": sentinel, "active": sentinel},
                ]))]
            self.assertNotIn(sentinel, json.dumps(results) + output.getvalue()
                             + errors.getvalue() + logs.getvalue())
        finally:
            logging.getLogger().removeHandler(handler)

    def test_schema_guard_before_construction(self):
        rv._assert_inline(rv._schema())
        for key in ("$ref", "$dynamicRef", "$recursiveRef", "$id", "$schema",
                    "id", "$vocabulary"):
            schema = rv._schema()
            schema["allOf"] = [{key: "https://invalid.example/resource"}]
            with self.subTest(key=key), patch.object(rv, "_schema", return_value=schema):
                with patch.object(rv, "Draft202012Validator") as constructor:
                    with self.assertRaisesRegex(ValueError, "^INVALID_SCHEMA$"):
                        rv._make_validator()
                    constructor.assert_not_called()

    def test_no_retrieval_and_fail_closed_callback(self):
        retrieve = Mock(return_value=object())
        validator = rv._make_validator(retrieve)
        self.assertTrue(validator.is_valid({"id": "a", "active": True}))
        retrieve.assert_not_called()
        # Exercise the configured registry separately; no schema with refs is accepted.
        from referencing.exceptions import Unretrievable
        with self.assertRaises(Unretrievable):
            validator._registry.get_or_retrieve("https://invalid.example/resource")
        retrieve.assert_called_once()


if __name__ == "__main__":
    unittest.main()

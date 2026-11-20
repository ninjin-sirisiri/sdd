import unittest

from upstream.vendor import ALLOWED_PARAMS, validate_params


class VendorSchemaTests(unittest.TestCase):
    def test_allowed_parameters_are_the_vendor_schema(self) -> None:
        self.assertEqual(ALLOWED_PARAMS, {"after_id", "limit"})

    def test_accepts_cursor_parameters(self) -> None:
        params = {"after_id": 3, "limit": 2}
        self.assertEqual(validate_params(params), params)

    def test_rejects_offset(self) -> None:
        with self.assertRaises(ValueError):
            validate_params({"limit": 2, "offset": 0})

    def test_rejects_missing_limit(self) -> None:
        with self.assertRaises(ValueError):
            validate_params({"after_id": 1})

"""
Registration Service Tests
===========================
Unit tests for ``samplesheet_registration_service``. All network calls are
mocked — no live requests are made.

Author: Nika Iremadze
"""

import unittest
from unittest import mock

from sample_sheet_generator.services import samplesheet_registration_service as reg


SERVICE = "sample_sheet_generator.services.samplesheet_registration_service"


def _make_response(status_code=200, json_data=None, text=""):
    resp = mock.Mock()
    resp.status_code = status_code
    resp.text = text
    if json_data is None:
        resp.json.side_effect = ValueError("no json")
    else:
        resp.json.return_value = json_data
    return resp


# =============================================================================
# build_payload
# =============================================================================

class TestBuildPayload(unittest.TestCase):
    def _samples(self):
        return [
            {
                "Sample_ID": "NA12878",
                "Library_name": "L1040",
                "Index_Barcode_Num": "Z0025",
                "Index_Barcode_Sequence": "CTCGAGATTGATGAT",
                "application_type": "native",
            },
            {
                "Sample_ID": "NA12879",
                "Library_name": "L1041",
                "Index_Barcode_Num": "Z0027",
                "Index_Barcode_Sequence": "CACTGTCAGCCAGAT",
            },
        ]

    def test_name_composition(self):
        payload = reg.build_payload(
            "pool1", 4, False, {"destinationTag": "ultima"}, self._samples())
        self.assertEqual(payload["samples"][0]["name"], "NA12878@L1040")
        self.assertEqual(payload["samples"][1]["name"], "NA12879@L1041")

    def test_index_fields(self):
        payload = reg.build_payload("pool1", 4, False, {}, self._samples())
        self.assertEqual(payload["samples"][0]["indexId"], "Z0025")
        self.assertEqual(payload["samples"][0]["indexSequence"], "CTCGAGATTGATGAT")

    def test_application_type_mapping_and_default(self):
        payload = reg.build_payload("pool1", 4, False, {}, self._samples())
        # Present on first sample, defaulted to "" on the second.
        self.assertEqual(payload["samples"][0]["application_type"], "native")
        self.assertEqual(payload["samples"][1]["application_type"], "")

    def test_optional_fields_mapped(self):
        samples = [{
            "Sample_ID": "S1", "Library_name": "L1",
            "Index_Barcode_Num": "Z1", "Index_Barcode_Sequence": "ACGT",
            "application_type": "native", "material": "DNA",
            "alignment": "hg38", "output_type": "cram",
            "secondary_analysis": "germline",
        }]
        payload = reg.build_payload("pool1", 4, False, {}, samples)
        s = payload["samples"][0]
        self.assertEqual(s["material"], "DNA")
        self.assertEqual(s["alignment"], "hg38")
        self.assertEqual(s["output_type"], "cram")
        self.assertEqual(s["secondary_analysis"], "germline")

    def test_mapping_id_coerced_to_int(self):
        payload = reg.build_payload("pool1", "4", True, {}, self._samples())
        self.assertEqual(payload["applicationMappingId"], 4)
        self.assertIsInstance(payload["applicationMappingId"], int)

    def test_max_flag_and_destination(self):
        payload = reg.build_payload(
            "pool1", 4, True, {"destinationTag": "ultima"}, self._samples())
        self.assertTrue(payload["max"])
        self.assertEqual(payload["globalAttributes"]["destinationTag"], "ultima")

    def test_no_destination_yields_empty_global_attributes(self):
        payload = reg.build_payload("pool1", 4, False, {}, self._samples())
        self.assertEqual(payload["globalAttributes"], {})

    def test_library_tube_barcode_optional(self):
        without = reg.build_payload("pool1", 4, False, {}, self._samples())
        self.assertNotIn("libraryTubeBarcode", without)
        with_tube = reg.build_payload(
            "pool1", 4, False, {}, self._samples(),
            library_tube_barcode="tube-123")
        self.assertEqual(with_tube["libraryTubeBarcode"], "tube-123")


# =============================================================================
# library pool name building
# =============================================================================

class TestLibraryPoolName(unittest.TestCase):
    def test_compact_consecutive(self):
        names = ["L1250", "L1251", "L1252", "L1253", "L1254", "L1255"]
        self.assertEqual(reg.compact_library_names(names), "L1250-L1255")

    def test_compact_with_gap(self):
        names = ["L1250", "L1251", "L1252", "L1260"]
        self.assertEqual(reg.compact_library_names(names), "L1250-L1252_L1260")

    def test_compact_single(self):
        self.assertEqual(reg.compact_library_names(["L1250"]), "L1250")

    def test_compact_dedupes_and_preserves_order(self):
        names = ["L5", "L5", "L6"]
        self.assertEqual(reg.compact_library_names(names), "L5-L6")

    def test_compact_non_numeric(self):
        names = ["libA", "libB"]
        self.assertEqual(reg.compact_library_names(names), "libA_libB")

    def test_compact_empty(self):
        self.assertEqual(reg.compact_library_names([]), "")

    def test_build_name_with_cr0id(self):
        samples = [{"Library_name": "L1250"}, {"Library_name": "L1251"}]
        name = reg.build_library_pool_name({"CR0ID": "CR0-679"}, samples)
        self.assertEqual(name, "CR0-679_L1250-L1251")

    def test_build_name_without_cr0id(self):
        samples = [{"Library_name": "L1250"}, {"Library_name": "L1251"}]
        name = reg.build_library_pool_name({}, samples)
        self.assertEqual(name, "L1250-L1251")

    def test_build_name_empty(self):
        self.assertEqual(reg.build_library_pool_name({}, []), "")


# =============================================================================
# authenticate
# =============================================================================

class TestAuthenticate(unittest.TestCase):
    @mock.patch(f"{SERVICE}.requests.post")
    def test_success(self, mock_post):
        mock_post.return_value = _make_response(200, {"token": "JWT123"})
        token, error = reg.authenticate("https://host", "a@b.com", "pw")
        self.assertEqual(token, "JWT123")
        self.assertIsNone(error)

    @mock.patch(f"{SERVICE}.requests.post")
    def test_http_error(self, mock_post):
        mock_post.return_value = _make_response(401, text="unauthorized")
        token, error = reg.authenticate("https://host", "a@b.com", "pw")
        self.assertIsNone(token)
        self.assertIn("401", error)


# =============================================================================
# check_existing_pool
# =============================================================================

class TestCheckExistingPool(unittest.TestCase):
    @mock.patch(f"{SERVICE}.requests.get")
    def test_exists_via_total(self, mock_get):
        mock_get.return_value = _make_response(200, {"total": 1, "pools": [{}]})
        exists, error = reg.check_existing_pool("https://host", "JWT", "pool1")
        self.assertTrue(exists)
        self.assertIsNone(error)

    @mock.patch(f"{SERVICE}.requests.get")
    def test_not_exists_via_total(self, mock_get):
        mock_get.return_value = _make_response(200, {"total": 0, "pools": []})
        exists, error = reg.check_existing_pool("https://host", "JWT", "pool1")
        self.assertFalse(exists)
        self.assertIsNone(error)

    @mock.patch(f"{SERVICE}.requests.get")
    def test_bare_list(self, mock_get):
        mock_get.return_value = _make_response(200, [{"id": 1}])
        exists, error = reg.check_existing_pool("https://host", "JWT", "pool1")
        self.assertTrue(exists)

    @mock.patch(f"{SERVICE}.requests.get")
    def test_http_error_returns_error(self, mock_get):
        mock_get.return_value = _make_response(500, text="boom")
        exists, error = reg.check_existing_pool("https://host", "JWT", "pool1")
        self.assertFalse(exists)
        self.assertIsNotNone(error)


# =============================================================================
# register_library_pool
# =============================================================================

class TestRegisterLibraryPool(unittest.TestCase):
    def _payload(self):
        return {"libraryPool": "pool1", "applicationMappingId": 4,
                "max": False, "samples": [{}], "globalAttributes": {}}

    @mock.patch(f"{SERVICE}.requests.post")
    @mock.patch(f"{SERVICE}.check_existing_pool")
    @mock.patch(f"{SERVICE}.authenticate")
    def test_success(self, mock_auth, mock_check, mock_post):
        mock_auth.return_value = ("JWT", None)
        mock_check.return_value = (False, None)
        mock_post.return_value = _make_response(201)
        ok, msg = reg.register_library_pool(
            "https://host", "a@b.com", "pw", self._payload())
        self.assertTrue(ok)
        self.assertIn("pool1", msg)

    @mock.patch(f"{SERVICE}.authenticate")
    def test_auth_failure_aborts(self, mock_auth):
        mock_auth.return_value = (None, "Authentication failed")
        ok, msg = reg.register_library_pool(
            "https://host", "a@b.com", "pw", self._payload())
        self.assertFalse(ok)
        self.assertIn("Authentication failed", msg)

    @mock.patch(f"{SERVICE}.requests.post")
    @mock.patch(f"{SERVICE}.check_existing_pool")
    @mock.patch(f"{SERVICE}.authenticate")
    def test_duplicate_blocks_registration(self, mock_auth, mock_check, mock_post):
        mock_auth.return_value = ("JWT", None)
        mock_check.return_value = (True, None)
        ok, msg = reg.register_library_pool(
            "https://host", "a@b.com", "pw", self._payload())
        self.assertFalse(ok)
        self.assertIn("already exists", msg)
        mock_post.assert_not_called()

    @mock.patch(f"{SERVICE}.requests.post")
    @mock.patch(f"{SERVICE}.check_existing_pool")
    @mock.patch(f"{SERVICE}.authenticate")
    def test_post_http_error(self, mock_auth, mock_check, mock_post):
        mock_auth.return_value = ("JWT", None)
        mock_check.return_value = (False, None)
        mock_post.return_value = _make_response(400, text="bad payload")
        ok, msg = reg.register_library_pool(
            "https://host", "a@b.com", "pw", self._payload())
        self.assertFalse(ok)
        self.assertIn("400", msg)

    @mock.patch(f"{SERVICE}.requests.post")
    @mock.patch(f"{SERVICE}.check_existing_pool")
    @mock.patch(f"{SERVICE}.authenticate")
    def test_skip_duplicate_check(self, mock_auth, mock_check, mock_post):
        mock_auth.return_value = ("JWT", None)
        mock_post.return_value = _make_response(201)
        ok, _ = reg.register_library_pool(
            "https://host", "a@b.com", "pw", self._payload(),
            check_duplicate=False)
        self.assertTrue(ok)
        mock_check.assert_not_called()


# =============================================================================
# upload_sample_sheet
# =============================================================================

class TestUploadSampleSheet(unittest.TestCase):
    def setUp(self):
        import tempfile
        self._tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False)
        self._tmp.write("[Samples]\nSample_ID\nS1\n")
        self._tmp.close()
        self.path = self._tmp.name

    def tearDown(self):
        import os
        if os.path.exists(self.path):
            os.remove(self.path)

    @mock.patch(f"{SERVICE}.requests.post")
    @mock.patch(f"{SERVICE}.authenticate")
    def test_success(self, mock_auth, mock_post):
        mock_auth.return_value = ("JWT", None)
        mock_post.return_value = _make_response(200)
        ok, msg = reg.upload_sample_sheet(
            "https://host", "a@b.com", "pw", self.path)
        self.assertTrue(ok)
        self.assertIn("New", msg)

    @mock.patch(f"{SERVICE}.authenticate")
    def test_auth_failure_aborts(self, mock_auth):
        mock_auth.return_value = (None, "Authentication failed")
        ok, msg = reg.upload_sample_sheet(
            "https://host", "a@b.com", "pw", self.path)
        self.assertFalse(ok)
        self.assertIn("Authentication failed", msg)

    @mock.patch(f"{SERVICE}.requests.post")
    @mock.patch(f"{SERVICE}.authenticate")
    def test_http_error(self, mock_auth, mock_post):
        mock_auth.return_value = ("JWT", None)
        mock_post.return_value = _make_response(500, text="boom")
        ok, msg = reg.upload_sample_sheet(
            "https://host", "a@b.com", "pw", self.path)
        self.assertFalse(ok)
        self.assertIn("500", msg)


if __name__ == "__main__":
    unittest.main()

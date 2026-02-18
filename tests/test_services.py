import unittest
from sample_sheet_generator.services import sample_service, io_service
from sample_sheet_generator.constants import CHECK_OFF

class TestSampleService(unittest.TestCase):
    def test_validate_sample_id_valid(self):
        self.assertTrue(sample_service.validate_sample_id('Sample_123'))
        self.assertTrue(sample_service.validate_sample_id('A-B_C'))

    def test_validate_sample_id_invalid(self):
        self.assertFalse(sample_service.validate_sample_id('Sample!'))
        self.assertFalse(sample_service.validate_sample_id('123@'))

    def test_find_duplicates(self):
        samples = [
            {"Sample_ID": "A"},
            {"Sample_ID": "B"},
            {"Sample_ID": "A"},
        ]
        dups = sample_service.find_duplicates(samples)
        self.assertEqual(dups['sample_id_duplicates'], ['A'])
        self.assertEqual(dups['barcode_duplicates'], [])

    def test_build_sample_data(self):
        sid, lib, bc_num, bc_seq = "S1", "Lib", "BC1", "SEQ1"
        sample, tree_vals = sample_service.build_sample_data(sid, lib, bc_num, bc_seq)
        self.assertEqual(sample["Sample_ID"], sid)
        self.assertEqual(tree_vals[0], CHECK_OFF)
        self.assertEqual(tree_vals[1], sid)

class TestIOService(unittest.TestCase):
    def test_parse_clipboard(self):
        text = "Sample_ID\tLibrary_name\tIndex_Barcode_Num\tIndex_Barcode_Sequence\nA\tLib1\tBC1\tSEQ1"
        barcodes = {"BC1": "SEQ1"}
        optional_columns = []
        application_types = {}
        current_app = "WGS Native"
        added, skipped = io_service.parse_clipboard(
            text,
            barcodes=barcodes,
            optional_columns=optional_columns,
            application_types=application_types,
            current_app=current_app,
        )
        self.assertEqual(len(added), 2)
        self.assertEqual(added[1]["Sample_ID"], "A")

if __name__ == "__main__":
    unittest.main()

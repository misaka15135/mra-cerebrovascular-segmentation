"""Protect data-role identification from silent use of placeholder/template masks."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("manifest", Path(__file__).resolve().parents[1] / "tools/corpus_manifest.py")
manifest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manifest)

class DataRoles(unittest.TestCase):
    def test_empty_segmentation_never_becomes_reference(self):
        self.assertEqual(manifest.role("case/Data/TOFSeg.seg.nrrd", {"sizes": "1 1 1"}), "empty_placeholder")
    def test_nonvascular_masks_and_templates_are_not_vessel_reference(self):
        for name in ["brainMask.seg.nrrd", "t1wBrainMask.seg.nrrd", "MNI_T1W.nrrd"]:
            self.assertEqual(manifest.role(name, {"sizes": "182 218 182"}), "other_scene_asset")
    def test_different_case_formats_keep_candidate_status(self):
        self.assertEqual(manifest.role("interpTOF.nrrd"), "tof_image_candidate")
        self.assertEqual(manifest.role("TOF.nrrd"), "tof_image_candidate")
        self.assertEqual(manifest.role("VN_vmtk_Name.mrk.json"), "semantic_markup_candidate")

if __name__ == "__main__":
    unittest.main()

"""Prevent incomplete/ambiguous sparse labels from becoming dense background GT."""
import copy
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mra.data.labels import IGNORE_INDEX, LabelSchema, markup_states, sparse_voxel_targets, paired_vtk_member


class LabelContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = LabelSchema.load(ROOT / "configs/labels/legacy41_v1.json")

    def test_grid_prefix_and_alias_do_not_destroy_vessel_digits(self):
        self.assertEqual(self.schema.classify(" 123: r2c2 ").state, "grid_reference")
        self.assertEqual(self.schema.classify("23: LA2").legacy_id, 6)
        self.assertEqual(self.schema.classify(" Ots' ").normalized, "OTS")
        self.assertEqual(self.schema.classify("RICA").state, "supported")

    def test_unknown_empty_and_known_unsupported_stay_distinct(self):
        self.assertEqual(self.schema.classify(None).state, "unannotated")
        self.assertEqual(self.schema.classify(" ").state, "unannotated")
        self.assertEqual(self.schema.classify("RSTA_typo").state, "unknown_token")
        ots = self.schema.classify("Ots")
        self.assertEqual((ots.state, ots.legacy_id, ots.model_index), ("unsupported_class", 22, None))
        self.assertEqual(self.schema.classify("RSAT").legacy_id, 37)
        self.assertNotEqual(self.schema.classify("RSAT"), self.schema.classify("RSTA"))

    def test_checkpoint_index_is_not_class_id_minus_one(self):
        self.assertEqual(self.schema.classify("RA1").legacy_id, 23)
        self.assertEqual(self.schema.classify("RA1").model_index, 21)
        self.assertEqual(len(self.schema.supported_ids), 40)
        self.assertNotIn(42, self.schema.supported_ids)
        self.assertFalse(self.schema.document["common38"]["equivalence_claim"])

    def test_ambiguous_alias_and_duplicate_model_index_rejected(self):
        doc = copy.deepcopy(self.schema.document)
        doc["classes"][0]["model_index"] = doc["classes"][1]["model_index"]
        with self.assertRaises(ValueError): LabelSchema(doc)
        doc = copy.deepcopy(self.schema.document)
        doc["normalization"]["aliases_after_upper"]["X"] = "NOT_A_CLASS"
        with self.assertRaises(ValueError): LabelSchema(doc)

    def test_hidden_defined_labels_valid_but_undefined_or_nan_ignored(self):
        def p(label, status="defined", pos=None):
            return {"label": label, "positionStatus": status, "position": pos or [1., 2., 3.], "visibility": False}
        records, conflicts = markup_states({"controlPoints": [p("LA1"), p("LA1", "undefined"),
                p("RA1", pos=[float("nan"), 2., 3.]), p("r2c2")]}, self.schema)
        self.assertEqual([r["eligible_label_point"] for r in records], [True, False, False, False])
        self.assertEqual(conflicts, [])

    def test_conflicting_local_anchors_are_flagged_without_cross_node_inference(self):
        points = [{"label": name, "positionStatus": "defined", "position": [1, 2, 3]} for name in ["LA1", "RA1"]]
        records, conflicts = markup_states({"controlPoints": points}, self.schema)
        self.assertEqual(len(conflicts), 1)
        self.assertFalse(any(r["eligible_label_point"] for r in records))

    def test_sparse_coverage_never_fills_unannotated_with_background(self):
        target, coverage, conflict, counts = sparse_voxel_targets((3, 3, 3), [((0, 0, 0), 5),
            ((1, 0, 0), 22), ((2, 0, 0), None), ((0, 1, 0), 0), ((0, 2, 0), True), ((1, 2, 0), 5.0)], self.schema.supported_ids)
        self.assertEqual(int(coverage.sum()), 1)
        self.assertTrue(np.all(target[~coverage] == IGNORE_INDEX))
        self.assertFalse(np.any(target == 0))
        self.assertFalse(conflict.any())
        self.assertEqual(counts["unsupported_or_unannotated"], 5)

    def test_conflict_is_sticky_under_repeated_or_reordered_observations(self):
        samples = [((1, 1, 1), 5), ((1, 1, 1), 23), ((1, 1, 1), 5)]
        a = sparse_voxel_targets((3, 3, 3), samples, self.schema.supported_ids)
        b = sparse_voxel_targets((3, 3, 3), list(reversed(samples)), self.schema.supported_ids)
        self.assertTrue(a[2][1, 1, 1]); self.assertFalse(a[1].any())
        self.assertEqual(a[0][1, 1, 1], IGNORE_INDEX)
        np.testing.assert_array_equal(a[0], b[0])

    def test_bounds_region_and_noninteger_indices_checked(self):
        region = np.zeros((2, 2, 2), dtype=bool); region[0, 0, 0] = True
        _, coverage, _, counts = sparse_voxel_targets((2, 2, 2), [((-1, 0, 0), 5),
             ((1, 1, 1), 5), ((0, 0, 0), 5)], self.schema.supported_ids, region)
        self.assertEqual(int(coverage.sum()), 1)
        self.assertEqual(counts["out_of_bounds"], 1)
        self.assertEqual(counts["outside_valid_region"], 1)
        with self.assertRaises(ValueError):
            sparse_voxel_targets((2, 2, 2), [((0.5, 0, 0), 5)], self.schema.supported_ids)

    def test_known_unsupported_collision_does_not_leave_false_confidence(self):
        samples = [((0, 0, 0), 5), ((0, 0, 0), 22)]
        for data in [samples, list(reversed(samples))]:
            target, coverage, conflicts, _ = sparse_voxel_targets((1, 1, 1), data, self.schema.supported_ids)
            self.assertFalse(coverage.any())
            self.assertTrue(conflicts[0, 0, 0])
            self.assertEqual(target[0, 0, 0], IGNORE_INDEX)

    def test_paired_version_uses_matching_name_never_another_vtk(self):
        self.assertEqual(paired_vtk_member("Data/VN_skel_Name.mrk.json", ["Data/VN_skel.vtk", "Data/VN_vmtk.vtk"]), "Data/VN_skel.vtk")
        self.assertIsNone(paired_vtk_member("Data/newVesNet_Name.mrk.json", ["Data/oriVesNet.vtk"]))


if __name__ == "__main__":
    unittest.main()

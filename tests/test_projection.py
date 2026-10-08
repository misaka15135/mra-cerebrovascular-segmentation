"""Protection against cross-lumen supervision, ambiguity and missing labels."""
from pathlib import Path
import sys
import unittest
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mra.data.labels import IGNORE_INDEX, LabelSchema
from mra.geometry.space import Grid
from mra.data.projection import project_curves


class ProxyProjection(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.schema = LabelSchema.load(ROOT / "configs/labels/legacy41_v1.json")

    def run_case(self, mask, refs, radii=(.3,), grid=None):
        grid = grid or Grid(mask.shape, np.eye(4))
        ijk, results, report = project_curves(mask, grid, refs, self.schema, radii)
        arrays = []
        for r in results:
            out = np.full(mask.shape, IGNORE_INDEX); out[tuple(ijk.T)] = r["target"]; arrays.append(out)
        return arrays, results, report

    def test_nearby_disconnected_vessel_remains_uncovered(self):
        mask = np.zeros((6, 5, 3), dtype=bool); mask[1:5, 1, 1] = True; mask[1:5, 3, 1] = True
        arrays, _, _ = self.run_case(mask, [(np.array([[1, 1, 1], [4, 1, 1]]), "LA1")], [2.1])
        self.assertTrue(np.all(arrays[0][1:5, 1, 1] == 5))
        self.assertTrue(np.all(arrays[0][1:5, 3, 1] == IGNORE_INDEX))

    def test_same_component_does_not_allow_cross_background_shortcut(self):
        mask = np.zeros((7, 5, 3), dtype=bool); mask[1:6, 1, 1] = True; mask[1:6, 3, 1] = True; mask[5, 1:4, 1] = True
        arrays, _, report = self.run_case(mask, [(np.array([[1, 1, 1], [5, 1, 1]]), "LA1")], [2.1])
        self.assertEqual(report["mask_components_6"], 1)
        self.assertEqual(arrays[0][2, 3, 1], IGNORE_INDEX)
        self.assertGreater(report["rejected_nearest_seed_rays_at_max_radius"], 0)

    def test_conflicts_and_ots_exclusion_are_order_independent(self):
        mask = np.ones((3, 3, 3), dtype=bool); curve = np.array([[1, 1, 0], [1, 1, 2]])
        for other in ["RA1", "OTS", "unmapped", ""]:
            refs = [(curve, "LA1"), (curve, other)]
            a, ra, _ = self.run_case(mask, refs)
            b, rb, _ = self.run_case(mask, list(reversed(refs)))
            np.testing.assert_array_equal(a[0], b[0]); self.assertFalse(ra[0]["coverage"].any())
            self.assertTrue(ra[0]["conflict"].any()); self.assertTrue(rb[0]["conflict"].any())

    def test_grid_does_not_poison_valid_curve_and_empty_never_becomes_background(self):
        mask = np.ones((3, 3, 3), dtype=bool); curve = np.array([[1, 1, 0], [1, 1, 2]])
        a, _, _ = self.run_case(mask, [(curve, "LA1"), (curve, "r2c2")])
        self.assertEqual(a[0][1, 1, 1], 5); self.assertFalse(np.any(a[0] == 0))
        a, results, _ = self.run_case(mask, [])
        self.assertTrue(np.all(a[0] == IGNORE_INDEX)); self.assertFalse(results[0]["coverage"].any())

    def test_anisotropic_mm_radius_and_rigid_world_rotation(self):
        mask = np.ones((3, 3, 3), dtype=bool)
        grid = Grid(mask.shape, np.diag([2., 1., .5, 1.]))
        curve = grid.to_world([[1, 1, 0], [1, 1, 2]])
        a, _, _ = self.run_case(mask, [(curve, "LA1")], [1.1], grid)
        self.assertEqual(a[0][0, 1, 1], IGNORE_INDEX); self.assertEqual(a[0][1, 0, 1], 5)
        transform = np.eye(4); transform[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]; transform[:3, 3] = [20, -5, 3]
        rotated = Grid(mask.shape, transform @ grid.affine_ras)
        b, _, _ = self.run_case(mask, [(rotated.to_world([[1, 1, 0], [1, 1, 2]]), "LA1")], [1.1], rotated)
        np.testing.assert_array_equal(a[0], b[0])

    def test_broken_curve_is_not_used_to_bridge_components(self):
        mask = np.zeros((5, 3, 3), dtype=bool); mask[0:2, 1, 1] = True; mask[3:5, 1, 1] = True
        _, result, report = self.run_case(mask, [(np.array([[0, 1, 1], [4, 1, 1]]), "LA1")])
        self.assertFalse(result[0]["coverage"].any()); self.assertFalse(report["curves"][0]["retained"])
        self.assertEqual(report["retained_curve_count"], 0)

    def test_radius_sensitivity_has_no_automatically_selected_winner(self):
        mask = np.ones((3, 3, 3), dtype=bool); curve = np.array([[1, 1, 0], [1, 1, 2]])
        _, result, report = self.run_case(mask, [(curve, "LA1")], [.3, 1.1])
        self.assertGreater(result[1]["coverage"].sum(), result[0]["coverage"].sum())
        self.assertIsNone(report["clinical_accuracy"]); self.assertIsNone(report["primary_radius_mm"])

    def test_rejected_curve_valid_portions_veto_other_positive_labels(self):
        mask = np.ones((3, 3, 3), dtype=bool)
        bad = np.array([[1, 1, 0], [1, 1, 2], [5, 1, 2]])
        good = np.array([[1, 1, 0], [1, 1, 2]])
        arrays, results, report = self.run_case(mask, [(bad, "LA1"), (good, "RA1")])
        self.assertEqual(arrays[0][1, 1, 1], IGNORE_INDEX)
        self.assertTrue(results[0]["excluded"].any())
        self.assertGreater(report["curves"][0]["exclusion_seed_count"], 0)
        self.assertTrue(report["curve_review_required"]); self.assertFalse(report["training_ready"])

    def test_empty_mask_and_invalid_parameters(self):
        mask = np.zeros((2, 2, 2), dtype=bool)
        a, result, report = self.run_case(mask, [])
        self.assertTrue(np.all(a[0] == IGNORE_INDEX)); self.assertEqual(report["mask_voxels"], 0)
        with self.assertRaises(ValueError): self.run_case(mask, [], [-1])

    def test_same_class_seed_order_and_duplicates_are_reproducible(self):
        mask = np.zeros((7, 5, 3), dtype=bool)
        mask[1:6, 1, 1] = True; mask[1:6, 3, 1] = True; mask[5, 1:4, 1] = True
        refs = [(np.array([[1, 1, 1], [2, 1, 1]]), "LA1"),
                (np.array([[4, 3, 1], [5, 3, 1]]), "LA1")]
        a, _, _ = self.run_case(mask, refs, [2.1])
        b, _, _ = self.run_case(mask, list(reversed(refs))+refs, [2.1])
        np.testing.assert_array_equal(a[0], b[0])


if __name__ == "__main__": unittest.main()

"""Reject silent direction, crop, parent-transform and storage-order mistakes."""
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
import nibabel as nib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mra.geometry.space import (Grid, LPS_TO_RAS, apply_affine, points_to_ras, grid_from_nrrd,
        grid_from_nifti, integer_crop_offset, align_labels_to_grid, sample_nearest)
from mra.data.extract import parent_to_world, UnsupportedTransform, SceneBundle, safe_member


class PhysicalGeometry(unittest.TestCase):
    def test_nrrd_columns_oblique_nonisotropic_roundtrip(self):
        rotation = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
        matrix = rotation @ np.diag([.3, .7, 1.1])
        header = {"sizes": [4, 5, 6], "space directions": matrix.T, "space origin": [10, 20, -30],
                  "space": "left-posterior-superior", "space units": ["mm"]*3}
        grid = grid_from_nrrd(header)
        points = np.array([[0., 0., 0.], [2.5, 1.2, 4.1]])
        expected = (points @ matrix.T + header["space origin"]) * [-1, -1, 1]
        np.testing.assert_allclose(grid.to_world(points), expected)
        np.testing.assert_allclose(grid.to_ijk(expected), points, atol=1e-12)
        self.assertFalse(np.allclose(expected, points * [.3, .7, 1.1]))

    def test_parent_transform_applied_after_basis_flip(self):
        parent = np.eye(4); parent[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]; parent[:3, 3] = [4, 5, 6]
        np.testing.assert_allclose(points_to_ras([[1, 2, 3]], "LPS", parent), [[6, 4, 9]])

    def test_nested_inline_parent_direction_and_unknown_cycle_fail(self):
        one = np.eye(4); one[:3, 3] = [1, 2, 3]
        two = np.eye(4); two[:3, :3] = np.diag([-1, 1, 1])
        def text(m): return " ".join(str(x) for x in m.ravel())
        a = ET.Element("LinearTransform", {"id": "a", "references": "transform:b;", "matrixTransformToParent": text(one)})
        b = ET.Element("LinearTransform", {"id": "b", "matrixTransformFromParent": text(np.linalg.inv(two))})
        n = ET.Element("Model", {"references": "transform:a;"})
        np.testing.assert_allclose(parent_to_world(n, {"a": a, "b": b}), two @ one)
        b.set("references", "transform:a;")
        with self.assertRaises(UnsupportedTransform): parent_to_world(n, {"a": a, "b": b})
        with self.assertRaises(UnsupportedTransform): parent_to_world(n, {"a": ET.Element("Transform", {"id": "a"})})
        with self.assertRaises(UnsupportedTransform): parent_to_world(n, {})
        a.attrib.pop("references")
        a.set("references", "storage:external;")
        with self.assertRaises(UnsupportedTransform): parent_to_world(n, {"a": a})

    def test_crop_reflection_and_negative_offset_clip_without_resize(self):
        a = np.diag([-0.3, .5, .7, 1.]); a[:3, 3] = [100, -20, 30]
        target = Grid((5, 6, 7), a)
        b = a.copy(); b[:3, 3] = target.to_world([2, 1, 0])
        source = Grid((2, 3, 4), b)
        labels = np.arange(24, dtype=np.int16).reshape(source.shape)
        aligned = align_labels_to_grid(labels, source, target)
        np.testing.assert_array_equal(integer_crop_offset(source, target), [2, 1, 0])
        np.testing.assert_array_equal(aligned[2:4, 1:4, :4], labels)
        b[:3, 3] = target.to_world([-1, 1, 0]); source = Grid(labels.shape, b)
        aligned = align_labels_to_grid(labels, source, target)
        np.testing.assert_array_equal(aligned[0, 1:4, :4], labels[1])

    def test_nearest_resampling_preserves_categorical_labels(self):
        source = Grid((3, 3, 3), np.eye(4)); a = np.diag([.5, .5, .5, 1.]); target = Grid((5, 5, 5), a)
        labels = np.zeros(source.shape, dtype=np.uint8); labels[1, 1, 1] = 7
        out = align_labels_to_grid(labels, source, target)
        self.assertEqual(out[2, 2, 2], 7)
        self.assertEqual(set(np.unique(out)), {0, 7})
        self.assertIsNone(integer_crop_offset(source, target))

    def test_unknown_units_or_convention_multilayer_and_singular_rejected(self):
        h = {"sizes": [2, 3, 4], "space directions": np.eye(3), "space origin": [0, 0, 0], "space": "LPS"}
        with self.assertRaises(ValueError): grid_from_nrrd(h)
        self.assertEqual(grid_from_nrrd(h, assume_slicer_mm=True).shape, (2, 3, 4))
        with self.assertRaises(ValueError): points_to_ras([[1, 2, 3]], "unknown")
        with self.assertRaises(ValueError): Grid((2, 2, 2), np.zeros((4, 4)))
        h.update(sizes=[2, 2, 3, 4], **{"space directions": np.r_[[[np.nan]*3], np.eye(3)]})
        with self.assertRaises(ValueError): grid_from_nrrd(h, assume_slicer_mm=True)
        h["sizes"][0] = 1
        self.assertEqual(grid_from_nrrd(h, assume_slicer_mm=True).shape, (2, 3, 4))

    def test_sample_does_not_clamp_outside_points_into_vessels(self):
        grid = Grid((2, 2, 2), np.eye(4)); volume = np.ones(grid.shape, dtype=bool)
        values, valid = sample_nearest(volume, grid, [[-2, 0, 0], [0, 0, 0], [2, 0, 0]])
        np.testing.assert_array_equal(valid, [False, True, False])
        np.testing.assert_array_equal(values, [False, True, False])

    def test_nifti_mm_and_coded_affine_required(self):
        image = nib.Nifti1Image(np.zeros((2, 3, 4), dtype=np.uint8), np.eye(4))
        with self.assertRaises(ValueError): grid_from_nifti(image)
        image.header.set_xyzt_units("mm")
        self.assertEqual(grid_from_nifti(image).shape, (2, 3, 4))
        image.header["sform_code"] = 0; image.header["qform_code"] = 0
        with self.assertRaises(ValueError): grid_from_nifti(image)

    def test_member_mapping_and_archive_paths_fail_closed(self):
        for name in ["../secret", "/tmp/x", "C:/secret", "Data/../../x"]:
            with self.assertRaises(ValueError): safe_member(name)
        xml = b'<MRML><Model id="model" references="storage:s;transform:t;"/><ModelStorage id="s" fileName="Data/x.vtk"/><Transform id="t"/></MRML>'
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "scene.mrb"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("case/scene.mrml", xml); z.writestr("case/Data/x.vtk", b"VTK")
            with SceneBundle(path) as scene:
                self.assertEqual(scene.node_for_member("case/Data/x.vtk").get("id"), "model")
                with self.assertRaises(UnsupportedTransform): scene.transform("case/Data/x.vtk")
                with self.assertRaises(ValueError): scene.node_for_member("case/Data/absent.vtk")
                p = scene.extract_member("case/Data/x.vtk", Path(d) / "out")
                self.assertEqual(p.read_bytes(), b"VTK")
                with self.assertRaises(FileExistsError): scene.extract_member("case/Data/x.vtk", Path(d) / "out")


if __name__ == "__main__": unittest.main()

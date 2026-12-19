from pathlib import Path
import shutil

import nibabel as nib
import numpy as np
import pytest
from nibabel.affines import apply_affine

from mra import m1, s0
from mra.common import box_ras, box_slices, read_json, save_nii, write_json


def setup_mask(root, arr):
    save_nii(root / "src.nii", arr, np.eye(4))
    s0.prepare(root / "src.nii", root)
    s0.segment(root, probability=root / "src.nii")
    return m1.Masks(root)


def test_oblique_crop_and_probabilities(tmp_path):
    aff = np.array([[0, -1, 0, 3], [2, 0, 0.1, 2], [0, 0, 1.5, -2], [0, 0, 0, 1]])
    path = tmp_path / "src.nii.gz"
    save_nii(path, np.ones((8, 9, 10), np.float32), aff)
    rec = s0.prepare(path, tmp_path, spacing=[1, 1, 1], crop=[[1, 2, 1], [6, 8, 8]])
    assert rec["model"]["shape"] == [5, 6, 7]
    assert rec["model"]["axes"] == ["R", "A", "S"]
    native = apply_affine(rec["model_to_native"], [1, 2, 3])
    ras = apply_affine(rec["native"]["ijk_to_ras"], native)
    np.testing.assert_allclose(apply_affine(rec["model"]["ras_to_ijk"], ras), [1, 2, 3])
    np.testing.assert_allclose(apply_affine(rec["native_to_model"], native), [1, 2, 3])
    p = np.full((5, 6, 7), 0.5, np.float32)
    p[0] = 0.499
    save_nii(path, p, np.eye(4))
    with pytest.raises(ValueError, match="grid"):
        s0.segment(tmp_path, probability=path)
    p[1] = np.nan
    save_nii(path, p, rec["model"]["ijk_to_ras"])
    with pytest.raises(ValueError, match="finite"):
        s0.segment(tmp_path, probability=path)
    p[1] = 0.5
    save_nii(path, p, rec["model"]["ijk_to_ras"])
    s0.segment(tmp_path, probability=path)
    assert nib.load(tmp_path / "s0/P0.nii.gz").get_data_dtype() == np.float32
    b0 = nib.load(tmp_path / "s0/B0.nii.gz")
    assert b0.get_data_dtype() == np.uint8
    np.testing.assert_array_equal(np.asarray(b0.dataobj), p >= 0.5)
    with pytest.raises(FileExistsError):
        s0.segment(tmp_path, demo=True)


def test_nnunet_czyx_adapter(tmp_path, monkeypatch):
    folder = tmp_path / "model"
    write_json(folder / "dataset.json", {"labels": {"background": 0, "vessel": 1}})
    write_json(folder / "plans.json", {"image_reader_writer": "SimpleITKIO"})
    (folder / "fold_0").mkdir()
    (folder / "fold_0/checkpoint_best.pth").touch()
    image = tmp_path / "aligned.nii.gz"
    save_nii(image, np.zeros((3, 6, 5), np.float32), np.eye(4))

    def fake_predict(cmd, check):
        assert "--save_probabilities" in cmd and check
        assert (Path(cmd[cmd.index("-i") + 1]) / "case_0000.nii.gz").exists()
        out = Path(cmd[cmd.index("-o") + 1])
        shutil.copyfile(image, out / "case.nii.gz")
        values = np.zeros((2, 5, 6, 3))
        values[1, 4, 2, 1] = 0.8
        np.savez(out / "case.npz", probabilities=values)

    monkeypatch.setattr(s0.subprocess, "run", fake_predict)
    assert s0.nnunet(image, folder)[1, 2, 4] == 0.8


def test_components_order_centroid_recompute_and_skip(tmp_path):
    arr = np.zeros((10, 11, 9), np.uint8)
    arr[0, 0, 0] = 1
    arr[3:5, 3, 3] = 1
    arr[7, 7:10, 1] = 1
    masks = setup_mask(tmp_path, arr)
    rows = m1.components(arr, masks.model, margin=2)
    assert rows[0]["roi_ras"][0] == [0, 0, 0]
    assert rows[1]["id_ijk"] == [3, 3, 3]
    calls = []

    def expert(ctx):
        calls.append(ctx["component"]["volume"])
        if calls[-1] == 2:
            return dict(negative_ijk=[[3, 3, 3], [4, 3, 3]])
        return dict(reason="保留")

    result = masks.baseline(deta=3, expert=expert)
    assert calls == [1, 2, 1]  # keep is per version, V == deta is skipped
    assert masks.load(result["mask_version"]).sum() == 4
    assert masks.load("B0").sum() == 6
    masks.check_lineage(result["mask_version"], result)
    with pytest.raises(ValueError, match="descend"):
        masks.check_lineage("B0", result)
    with pytest.raises(FileExistsError):
        masks.baseline()


def test_directed_guards_patch_and_rollback(tmp_path):
    arr = np.zeros((8, 8, 8), np.uint8)
    arr[2:5, 2, 2] = 1
    masks = setup_mask(tmp_path, arr)
    handoff = masks.baseline(deta=2)
    roi = box_ras(masks.model, [1] * 3, [4] * 3)
    assert box_slices(masks.model, roi) == (slice(1, 4),) * 3
    for point, name in [([4, 2, 2], "inside_roi"), ([2, 2, 2], "protected"), ([1, 1, 1], "different")]:
        result = masks.review("B0", "M4", roi, "核验", negative_ijk=[point], protected_ijk=[[2, 2, 2]])
        assert result["mask_version"] == "B0" and not result["checks"][name]
        assert read_json(masks.out / "calls" / (result["call_id"] + ".json")) == result
    with pytest.raises(ValueError, match="voxel centre"):
        masks.review("B0", "M2", [[11] * 3, [12] * 3], "核验")

    def segment(tof, patch, pos, neg):
        assert tof.shape == patch.shape == (3, 3, 3)
        patch[tuple(pos.T)] = 1
        patch[tuple(neg.T)] = 0
        return patch

    def prompt(ctx):
        return dict(positive_local=[[0, 0, 0]], negative_local=[[2, 1, 1]], reason="局部提示")

    expert = m1.PromptedExpert(prompt, segment)
    result = masks.review("B0", "M2", roi, "核验", expert=expert, protected_ijk=[[2, 2, 2]])
    assert result["committed"] and result["negative_ijk"] == [[3, 2, 2]]
    child = masks.load(result["mask_version"])
    assert child[1, 1, 1] == 1 and child[3, 2, 2] == 0
    masks.check_lineage(result["mask_version"], handoff)
    np.testing.assert_array_equal(masks.load("B0"), arr)


def test_cycle_guard_and_foreground_centroid(tmp_path):
    arr = np.zeros((8, 8, 8), np.uint8)
    arr[1:4, 1:4, 2] = 1
    arr[2, 2, 2] = 0
    masks = setup_mask(tmp_path, arr)
    row = m1.components(arr, masks.model)[0]
    assert arr[tuple(row["id_ijk"])] and row["volume"] == 8

    def toggle(ctx):
        return {"positive_ijk" if ctx["component"]["volume"] == 8 else "negative_ijk": [[2, 2, 2]]}

    handoff = masks.baseline(deta=10, expert=toggle)
    last = read_json(masks.out / "calls" / (handoff["calls"][-1] + ".json"))
    assert len(handoff["calls"]) == 2 and not last["checks"]["no_cycle"]


def test_malformed_candidate_is_archived_without_editing(tmp_path):
    arr = np.zeros((6, 6, 6), np.uint8)
    masks = setup_mask(tmp_path, arr)
    result = masks.review("B0", "M2", [[0] * 3, [2] * 3], "测试无效候选", candidate=arr[:3])
    assert result["mask_version"] == "B0" and not result["checks"]["valid_proposal"]
    assert not (masks.out / "masks").exists()
    assert read_json(masks.out / "calls" / (result["call_id"] + ".json")) == result


def test_small_window_matches_full_resampling(tmp_path):
    data = np.arange(31 * 28 * 33, dtype=np.float32).reshape(31, 28, 33)
    aff = np.array([[1, -0.17, 0, 3], [0.17, 1, 0.1, 2], [0, 0, 1.5, -2], [0, 0, 0, 1]])
    path = tmp_path / "source.nii.gz"
    save_nii(path, data, aff)
    s0.prepare(path, tmp_path / "full")
    record = s0.prepare(path, tmp_path / "small", center_size=(7, 8, 9))
    full = nib.load(tmp_path / "full/s0/aligned.nii.gz").get_fdata()
    small = nib.load(tmp_path / "small/s0/aligned.nii.gz").get_fdata()
    box = tuple(slice(a, b) for a, b in zip(*record["crop_ijk"]))
    np.testing.assert_allclose(full[box], small, atol=0.005)

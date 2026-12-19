"""Portable CPU acceptance, including failures at the expert boundary."""

import json
from pathlib import Path
import shutil
import subprocess
import sys

import nibabel as nib
import numpy as np
import pytest

from mra import acceptance, demo, m1, m4, s0
from mra.common import digest, file_hash, read_json, save_nii
from mra.handoff import label_codes


def test_portable_cli_needs_no_previous_project_or_models(tmp_path):
    # Run from a stand-alone copy and make sure no installed project paths are required.
    shutil.copytree(
        Path(acceptance.__file__).parent, tmp_path / "mra", ignore=shutil.ignore_patterns("__pycache__")
    )
    command = [sys.executable, "-E", "-m", "mra", "accept", "--case", "fixture"]
    response = subprocess.run(command, cwd=tmp_path, capture_output=True, check=True)
    report = json.loads(response.stdout)
    root = tmp_path / report.pop("case")
    assert report == read_json(root / "acceptance.json")
    assert report["synthetic_checks"] == "passed" and report["status"] == "draft"
    assert report["foreground_voxels"] == {"B0": 32, "M1": 31, "M4": 30}
    assert (root / report["export"] / "draft.nii.gz").exists()
    assert not list(root.rglob("final.nii.gz"))
    before = file_hash(root / "acceptance.json")
    duplicate = subprocess.run(command, cwd=tmp_path, capture_output=True)
    assert duplicate.returncode == 2 and before == file_hash(root / "acceptance.json")


def test_frozen_fudan_export_codes():
    # Digest of the original Fudan vessel IDs plus Background and Unknown.
    assert digest(label_codes()) == "2bf2841e6fda63eee5192fa2d934b40d587dbe410863dec9a0b72fda653b9b9b"


def test_wrong_native_voxel_fails_acceptance(tmp_path, monkeypatch):
    real = demo.run

    def wrong_label(root):
        result = real(root)
        path = Path(result["output"]) / "draft.nii.gz"
        image = nib.load(path)
        data = np.asarray(image.dataobj).copy()
        data[0, 0, 0] = 10
        save_nii(path, data, image.affine)
        return result

    monkeypatch.setattr(demo, "run", wrong_label)
    root = tmp_path / "phantom"
    with pytest.raises(ValueError, match="native voxel labels"):
        acceptance.run(root)
    assert not (root / "acceptance.json").exists()


def test_nonfinite_expert_reply_keeps_parent_and_continues(tmp_path):
    root = tmp_path / "case"
    graph, labels = demo.baseline(root)

    def expert(context):
        result = demo.label_expert(context)
        if result["action"] == "relabel":
            result["confidence"] = float("nan")
        return result

    audit = m4.Audit(root, label_expert=expert)
    result = audit.run(graph, labels)
    assert result["attempts"] == result["unresolved"] == 2
    assert result["label_version"] == labels["label_version"]
    first = read_json(audit.out / "attempts/00001.json")
    assert not first["accepted"] and "JSON" in first["reason"]
    assert m4.Audit.replay(root, result["run_id"])["history_hash"] == result["history_hash"]


def test_malformed_image_reason_cannot_leave_orphan_version(tmp_path):
    root = tmp_path / "case"
    graph, _ = demo.baseline(root)
    masks = m1.Masks(root)
    previous = set((masks.out / "masks").iterdir())
    result = masks.review(
        graph["mask_version"],
        "M2",
        np.array([[-4, -3, -4], [-1, -1, -2]]),
        "测试",
        negative_ijk=[[17, 13, 9]],
        reason=float("nan"),
    )
    assert not result["committed"] and "reason" in result["reason"]
    assert read_json(masks.out / "calls" / (result["call_id"] + ".json")) == result
    assert set((masks.out / "masks").iterdir()) == previous


def test_missing_model_never_uses_demo_backend(tmp_path):
    source = tmp_path / "tof.nii"
    demo.phantom(source)
    s0.prepare(source, tmp_path)
    with pytest.raises(FileNotFoundError):
        s0.segment(tmp_path, model_folder=tmp_path / "missing")
    for artifact in ("P0.nii.gz", "B0.nii.gz", "initial.json"):
        assert not (tmp_path / "s0" / artifact).exists()

"""One-command acceptance of the CPU fixture. No clinical input or model weights."""

from __future__ import annotations

from pathlib import Path

import nibabel as nib
import numpy as np

from . import demo
from .common import array_hash, check_grid, read_json, write_json
from .handoff import Case
from .m1 import Masks
from .m4 import Audit


def _require(condition, message):
    if not condition:
        raise ValueError(f"synthetic acceptance failed: {message}")


def _tables(masks, folder):
    case = Case(masks, read_json(folder / "graph.json"), read_json(folder / "labels.json"))
    case.check_source()
    return case


def _check_export(root, result):
    folder = root / "m4" / result["run_id"] / "export"
    stored = read_json(folder / "result.json")
    issues = read_json(folder / "issues.json")
    _require(
        stored["demo"] and stored["status"] == "draft" and not (folder / "final.nii.gz").exists(),
        "demo export gate",
    )
    _require(
        stored["case_version"] == result["case_version"] == issues["case_version"]
        and stored["unresolved"] == len(issues["issues"]) == 1
        and issues["issues"][0]["segment_ids"] == ["C"],
        "unresolved segment C",
    )
    native = nib.load(root / "phantom.nii.gz")
    draft = nib.load(folder / "draft.nii.gz")
    _require(
        native.shape == draft.shape == (32, 40, 24)
        and np.allclose(native.affine, draft.affine, rtol=0, atol=1e-5),
        "native shape or affine",
    )
    # Independent reference in the original flipped and transposed phantom grid.
    expected = np.zeros(native.shape, dtype=np.uint8)
    for j, code in ((6, 10), (14, 2), (23, 255)):
        expected[j, 22:32, 10] = code
    _require(
        draft.get_data_dtype() == np.uint8
        and np.array_equal(draft.dataobj, expected)
        and stored["output_hash"] == array_hash(expected),
        "native voxel labels",
    )


def run(root):
    """Generate one new fixture, verify the stored outputs, replay and test rollback."""
    root = Path(root)
    first = demo.run(root)
    masks = Masks(root)
    start = masks.load("B0")
    p0 = nib.load(root / "s0/P0.nii.gz")
    b0 = nib.load(root / "s0/B0.nii.gz")
    for image in (p0, b0):
        check_grid(image, masks.model)
    _require(
        p0.get_data_dtype() == np.float32
        and b0.get_data_dtype() == np.uint8
        and np.array_equal(start, masks.p0 >= masks.initial["tau"])
        and start.sum() == 32,
        "P0 threshold and B0",
    )
    _require(
        np.allclose(
            np.array(masks.space["native_to_model"]) @ masks.space["model_to_native"],
            np.eye(4),
            rtol=0,
            atol=1e-6,
        ),
        "IJK transforms",
    )

    parent = _tables(masks, root / "mock")
    folder = root / "m4" / first["run_id"]
    final = _tables(masks, folder / "versions" / first["case_version"])
    _require(all(first[k] == v for k, v in final.refs().items()), "committed version")
    _require(
        len(parent.segments) == len(final.segments) == 3
        and parent.mask.sum() == 31
        and final.mask.sum() == 30,
        "M1 handoff or M2 rebuild",
    )
    attempts = [read_json(p) for p in sorted((folder / "attempts").glob("*.json"))]
    _require([item["accepted"] for item in attempts] == [True, True, False], "decision sequence")
    rename, edit, pending = attempts
    _require(
        rename["parent"] == parent.refs()
        and rename["candidate"] == edit["parent"]
        and rename["candidate"]["graph_hash"] == parent.graph_hash
        and edit["candidate"] == pending["parent"] == final.refs(),
        "parent and candidate links",
    )
    _require(
        [r["expert"] for r in edit["route"]] == ["M3", "M2", "M1", "M2-rebuild", "M3-update"]
        and edit["route"][2]["caller"] == "M2"
        and all(edit["case_mask_checks"].values()),
        "M2-directed repair",
    )
    _check_export(root, first)

    calls = set((root / "m1/calls").glob("*.json"))
    replay = Audit.replay(root, first["run_id"])
    _check_export(root, replay)
    _require(
        first["history_hash"] == replay["history_hash"]
        and calls == set((root / "m1/calls").glob("*.json")),
        "offline replay",
    )

    # A deliberately low threshold creates a new issue and must reject the rename.
    rollback = Audit(root, rules={"max_voxels": {"LM1": 1}}, label_expert=demo.label_expert, demo=True)
    retained = rollback.run(parent.graph, parent.labels)
    failed = read_json(rollback.out / "attempts/00001.json")
    _require(
        failed["new_issues"]
        and not failed["accepted"]
        and retained["case_version"] == parent.version
        and retained["status"] == "draft",
        "rollback after a new issue",
    )

    report = dict(
        synthetic_checks="passed",
        demo=True,
        status=first["status"],
        foreground_voxels={
            "B0": int(start.sum()),
            "M1": int(parent.mask.sum()),
            "M4": int(final.mask.sum()),
        },
        unresolved_segments=["C"],
        run_id=first["run_id"],
        replay_id=replay["run_id"],
        rollback_id=retained["run_id"],
        history_hash=first["history_hash"],
        output_hash=first["output_hash"],
        export=f"m4/{first['run_id']}/export",
    )
    write_json(root / "acceptance.json", report)
    return dict(report, case=str(root))

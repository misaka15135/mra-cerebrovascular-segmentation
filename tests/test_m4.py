from copy import deepcopy
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest

from mra import demo, m1, m4, s0
from mra.common import array_hash, digest, read_json, save_nii
from mra.handoff import Case, rule_issues


def attempts(audit):
    return [read_json(path) for path in sorted((audit.out / "attempts").glob("*.json"))]


def test_demo_routes_and_native_output(tmp_path):
    root = tmp_path / "phantom"
    result = demo.run(root)
    export = Path(result["output"])
    logs = [read_json(p) for p in sorted((export.parent / "attempts").glob("*.json"))]
    assert [r["accepted"] for r in logs] == [True, True, False]
    assert [r["expert"] for r in logs[1]["route"]] == ["M3", "M2", "M1", "M2-rebuild", "M3-update"]
    assert logs[1]["route"][2]["caller"] == "M2"
    assert result["status"] == "draft" and not (export / "final.nii.gz").exists()
    assert result["unresolved"] == 1
    issue = read_json(export / "issues.json")["issues"][0]
    assert issue["segment_ids"] == ["C"] and issue["parent"]["case_version"] == result["case_version"]
    img = nib.load(export / "draft.nii.gz")
    source = nib.load(root / "phantom.nii.gz")
    np.testing.assert_allclose(img.affine, source.affine)
    expected = np.zeros(source.shape, np.uint8)
    for j, code in [(6, 10), (14, 2), (23, 255)]:
        expected[j, 22:32, 10] = code
    np.testing.assert_array_equal(np.asarray(img.dataobj), expected)


@pytest.mark.parametrize(
    "fault",
    ["graph_version", "mask_hash", "missing_label", "overlap", "unknown_node", "off_mask", "wrong_grid"],
)
def test_bad_handoff_fails_closed(tmp_path, fault):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    if fault == "graph_version":
        t["graph_version"] = "stale"
    elif fault == "mask_hash":
        g["mask_hash"] = "stale"
    elif fault == "missing_label":
        t["rows"].pop()
    elif fault == "overlap":
        g["segments"][1]["voxels_ijk"].append(g["segments"][0]["voxels_ijk"][0])
    elif fault == "unknown_node":
        g["segments"][0]["end"] = "bad"
    elif fault == "off_mask":
        g["segments"][0]["voxels_ijk"][0] = [0, 0, 0]
    else:
        g["grid_id"] = "other"
    audit = m4.Audit(root)
    with pytest.raises(ValueError):
        audit.run(g, t)
    assert not (audit.out / "export").exists()


def test_label_rollback_new_issue_and_restricted_scope(tmp_path):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    original = deepcopy(t)
    audit = m4.Audit(root, label_expert=demo.label_expert, rules={"max_voxels": {"LM1": 1}})
    result = audit.run(g, t)
    assert attempts(audit)[0]["new_issues"]
    assert result["label_version"] == t["label_version"] and original == t

    def invalid(ctx):
        return dict(action="relabel", segment_id="B", label="LA1", confidence=1, reason="越界改标")

    audit = m4.Audit(root, label_expert=invalid)
    result = audit.run(g, t)
    assert result["unresolved"] == 2 and "target segment" in attempts(audit)[0]["reason"]


def test_m4_direct_call_and_unchanged_target_rollback(tmp_path):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    for row in t["rows"]:
        row.update(label="BA", confidence=0.91)

    def confirm(ctx):
        assert "top5" not in str(ctx)
        return dict(action="confirmed", reason="模拟核对")

    def persistent(ctx):
        return [
            dict(
                id="fixed",
                segment_ids=["B"],
                node_ids=["B0"],
                question="复核该处",
                roi_ras=[[-15, -5, -6], [2, 1, 0]],
                support="测试",
                counter="变异",
            )
        ]

    audit = m4.Audit(
        root,
        anatomy=persistent,
        label_expert=confirm,
        topology_expert=confirm,
        image_expert=demo.image_expert,
        rebuild=demo.rebuild,
    )
    result = audit.run(g, t)
    log = attempts(audit)[0]
    assert log["route"][2]["caller"] == "M4" and log["route"][2]["reply"]["committed"]
    assert log["candidate"] and not log["accepted"]
    assert result["mask_version"] == g["mask_version"] and result["unresolved"] == 1


def test_shared_node_rules_and_anchors(tmp_path):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    g["segments"][0]["end"] = "B0"
    t["graph_hash"] = digest(g)
    t["rows"][0].update(label="LM1", confidence=0.98)
    t["rows"].reverse()
    case = Case(m1.Masks(root), g, t)
    issues = list(rule_issues(case, {"review_pairs": [["BA", "LM1"]]}))
    pair = next(i for i in issues if i["id"].startswith("pair"))
    assert pair["node_ids"] == ["B0"] and pair["segment_ids"] == ["A", "B"]
    assert case.anchors(["B"], 0.9)[0]["offset_ras_mm"] == [-0.5, -8, 0]


def test_formal_gate_with_controlled_external_inputs(tmp_path):
    data = np.zeros((5, 6, 7), np.float32)
    data[1:3, 2, 2] = 1
    path = tmp_path / "test.nii.gz"
    save_nii(path, data, np.eye(4))
    s0.prepare(path, tmp_path)
    s0.segment(tmp_path, probability=path)
    masks = m1.Masks(tmp_path)
    masks.baseline(deta=2)
    points = np.argwhere(data).tolist()
    g = dict(
        graph_version="g",
        mask_version="B0",
        mask_hash=array_hash(masks.load("B0")),
        grid_id=masks.space["grid_id"],
        nodes=[dict(id=str(i), ras=p) for i, p in enumerate(points)],
        segments=[dict(id="v", start="0", end="1", centerline_ras=points, voxels_ijk=points)],
    )
    t = dict(
        graph_version="g",
        graph_hash=digest(g),
        label_version="l",
        rows=[dict(segment_id="v", label="BA", confidence=1, reason="测试夹具")],
    )
    assert m4.Audit(tmp_path).run(g, t)["status"] == "draft"
    result = m4.Audit(tmp_path, anatomy=lambda ctx: []).run(g, t)
    assert result["status"] == "final" and result["unresolved"] == 0
    assert (Path(result["output"]) / "final.nii.gz").exists()
    save_nii(tmp_path / "s0/original.nii.gz", data + 1, np.eye(4))
    with pytest.raises(ValueError, match="frozen original"):
        m4.Audit(tmp_path, anatomy=lambda ctx: []).run(g, t)


def test_invalid_rebuilt_lineage_keeps_case_parent(tmp_path):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    for row in t["rows"]:
        row.update(label="BA", confidence=0.9)

    def bad_rebuild(request):
        child, table = demo.rebuild(request)
        del child["lineage"]["B"]
        table["graph_hash"] = digest(child)
        return child, table

    audit = m4.Audit(
        root,
        rules={"max_voxels": {"BA": 10}},
        label_expert=demo.label_expert,
        topology_expert=demo.topology_expert,
        image_expert=demo.image_expert,
        rebuild=bad_rebuild,
    )
    result = audit.run(g, t)
    assert result["mask_version"] == g["mask_version"] and result["unresolved"] == 1
    assert "previous segment" in attempts(audit)[0]["reason"]


def test_window_demo_is_draft_even_without_foreground(tmp_path):
    path = tmp_path / "empty.nii.gz"
    save_nii(path, np.zeros((18, 19, 20), np.float32), np.eye(4))
    result = demo.run_window(tmp_path / "window", path, (6, 7, 8))
    assert result["status"] == "draft" and result["unresolved"] == 1
    output = Path(result["output"])
    assert read_json(output / "issues.json")["issues"][0]["id"] == "empty"
    assert nib.load(output / result["segmentation"]).shape == (18, 19, 20)


def test_issue_id_reused_on_different_segment_blocks_commit(tmp_path):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    for row in t["rows"]:
        row.update(label="BA", confidence=0.9)

    def anatomy(ctx):
        changed = ctx["labels"]["rows"][0]["label"] == "LM1"
        items = [dict(id="shared-id", node_ids=["C0" if changed else "B0"])]
        if not changed:
            items.insert(0, dict(id="target", node_ids=["A0"]))
        return [
            dict(
                **item,
                question="复核",
                support="测试",
                counter="变异",
                roi_ras=[[-16, -14, -8], [4, 12, 3]],
            )
            for item in items
        ]

    audit = m4.Audit(root, anatomy=anatomy, label_expert=demo.label_expert)
    result = audit.run(g, t)
    assert result["unresolved"] == 2 and result["label_version"] == t["label_version"]
    assert attempts(audit)[0]["new_issues"] == ["shared-id"]


def test_export_failure_does_not_publish(tmp_path, monkeypatch):
    root = tmp_path / "case"
    g, t = demo.baseline(root)
    audit = m4.Audit(root)

    def wrong_space(path, data, affine):
        save_nii(path, data, np.eye(4))

    monkeypatch.setattr(m4, "save_nii", wrong_space)
    with pytest.raises(ValueError, match="grid mismatch"):
        audit.run(g, t)
    assert not (audit.out / "export").exists()

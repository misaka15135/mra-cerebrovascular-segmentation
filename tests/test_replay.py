import json
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest

from mra import demo, m1, m4
from mra.__main__ import execute, parser
from mra.common import digest, file_hash, read_json
from mra.replay import ReplayError


@pytest.fixture
def recorded(tmp_path):
    root = tmp_path / "demo"
    result = demo.run(root)
    return root, Path(result["output"]).parent


def files(folder):
    return {p: file_hash(p) for p in folder.rglob("*") if p.is_file()}


def test_replay_route_and_native_labels_match_without_new_m1_edits(recorded, monkeypatch):
    root, source = recorded
    before = files(source) | files(root / "m1")
    original = read_json(source / "export/result.json")
    monkeypatch.setattr(m1.Masks, "review", lambda *a, **kw: pytest.fail("unexpected M1 edit"))
    args = parser().parse_args(["replay", "--case", str(root), "--run", source.name])
    replay = execute(args)
    output = Path(replay["output"])
    assert original["run_id"] == source.name and replay["run_id"] == output.parent.name
    assert output.parent != source and replay["replayed_from"] == source.name
    assert replay["status"] == "draft" and replay["unresolved"] == 1
    assert files(source) | files(root / "m1") == before
    for field in (
        "case_version",
        "mask_version",
        "label_version",
        "graph_hash",
        "history_hash",
        "output_hash",
    ):
        assert replay[field] == original[field]
    first = nib.load(source / "export/draft.nii.gz")
    second = nib.load(output / "draft.nii.gz")
    np.testing.assert_array_equal(first.affine, second.affine)
    np.testing.assert_array_equal(first.dataobj, second.dataobj)
    assert read_json(output / "issues.json") == read_json(source / "export/issues.json")
    for path in sorted((source / "attempts").glob("*.json")):
        log = read_json(path)
        assert log == read_json(output.parent / "attempts" / path.name)
        for entry in log["route"]:
            if entry["expert"] in ("M3", "M2", "M1"):
                request = entry["request"]
                assert request["parent"] == log["parent"]
                assert request["issue_id"] == log["issue_id"]
                assert entry["reply"]["request_id"] == digest(request)
                assert "top5" not in str(request)
                assert set(request["evidence_hashes"]) == {"tof", "p0", "mask"}


@pytest.mark.parametrize(
    "fault",
    [
        "parent",
        "expert",
        "target",
        "roi",
        "id",
        "call",
        "outcome",
        "issues",
        "history_hash",
        "output_hash",
        "start",
    ],
)
def test_corrupted_receipt_or_result_blocks_replay_export(recorded, fault):
    root, source = recorded
    path = source / "attempts/00002.json"
    row = read_json(path)
    if fault == "parent":
        row["parent"]["label_version"] = "stale"
    elif fault == "expert":
        row["route"][1]["expert"] = "M3"
    elif fault == "target":
        row["route"][0]["request"]["segment_ids"] = ["C"]
    elif fault == "roi":
        row["route"][2]["request"]["roi_ras"][0][0] += 1
    elif fault == "id":
        row["route"][0]["reply"]["request_id"] = "stale"
    elif fault == "call":
        row["route"][2]["reply"]["reason"] = "unrecorded edit"
    elif fault == "outcome":
        row["accepted"] = False
    elif fault == "issues":
        path = source / "export/issues.json"
        row = read_json(path)
        row["issues"][0]["segment_ids"] = ["B"]
    elif fault == "start":
        path = source / "start.json"
        row = read_json(path)
        row["label_version"] = "old"
    else:
        path = source / "export/result.json"
        row = read_json(path)
        row[fault] = "stale"
    path.write_text(json.dumps(row), encoding="utf-8")
    before = files(root / "m1")
    with pytest.raises(ReplayError):
        m4.Audit.replay(root, source.name)
    assert files(root / "m1") == before
    assert list((root / "m4").glob("*/export")) == [source / "export"]


def test_replay_handles_failed_rescan_and_direct_m4_hold(tmp_path):
    root = tmp_path / "case"
    graph, table = demo.baseline(root)

    def label(ctx):
        if ctx["issue"]["segment_ids"] == ["A"]:
            return demo.label_expert(ctx)
        return {"action": "confirmed", "reason": "模拟支持原标签"}

    audit = m4.Audit(
        root,
        rules={"max_voxels": {"LM1": 1}},
        label_expert=label,
        topology_expert=lambda ctx: {"action": "confirmed", "reason": "模拟拓扑正常"},
        image_expert=lambda ctx: {"reason": "影像证据不足"},
    )
    original = audit.run(graph, table)
    result = m4.Audit.replay(root, audit.out.name)
    logs = [read_json(p) for p in sorted((Path(result["output"]).parent / "attempts").glob("*.json"))]
    assert logs[0]["new_issues"] and not logs[0]["accepted"]
    assert logs[1]["route"][2]["request"]["caller"] == "M4" and not logs[1]["accepted"]
    assert result["case_version"] == original["case_version"] and result["unresolved"] == 2


def test_mismatched_live_request_id_does_not_apply_answer(tmp_path):
    root = tmp_path / "case"
    graph, table = demo.baseline(root)

    def stale(ctx):
        return dict(demo.label_expert(ctx), request_id="other-case")

    audit = m4.Audit(root, label_expert=stale)
    result = audit.run(graph, table)
    assert result["label_version"] == table["label_version"]
    assert "request_id" in read_json(audit.out / "attempts/00001.json")["reason"]
    request = read_json(root / "mock/graph.json")
    edit = audit.masks.review(
        request["mask_version"],
        "M4",
        [[-4, -3, -4], [-1, -1, -2]],
        "核验",
        request_id="current",
        expert=lambda ctx: dict(negative_ijk=[[17, 13, 9]], request_id="old"),
    )
    assert "request_id" in edit["reason"] and not edit["committed"]


def test_directed_request_omits_candidate_metadata(tmp_path):
    root = tmp_path / "case"
    graph, table = demo.baseline(root)
    graph["nodes"][0]["top5"] = ["private"]
    table["graph_hash"] = digest(graph)

    def anatomy(ctx):
        return [
            dict(
                id="extra",
                segment_ids=["B"],
                roi_ras=[[-4, -3, -4], [-1, -1, -2]],
                question="复核",
                support={"top5": ["private"]},
                counter="变异",
                top5=["private"],
            )
        ]

    def expert(ctx):
        assert "top5" not in str(ctx) and "private" not in str(ctx)
        return dict(action="uncertain", reason="无依据", request_id=ctx["request_id"])

    audit = m4.Audit(root, anatomy=anatomy, label_expert=expert)
    assert audit.run(graph, table)["unresolved"] == 3
    with pytest.raises(ReplayError, match="rule-based"):
        m4.Audit.replay(root, audit.out.name)

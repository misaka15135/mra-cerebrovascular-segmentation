import json
from pathlib import Path

import numpy as np
import pytest

from mra import demo, m1, m4, s0
from mra.__main__ import execute, parser
from mra.common import digest, read_json, save_nii
from mra.handoff import Case


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def make_case(root, intensity=1):
    root.mkdir()
    data = np.zeros((4, 4, 4), np.float32)
    data[1:3, 2, 2] = intensity
    source = root / "phantom.nii"
    save_nii(source, data, np.eye(4))
    s0.prepare(source, root)
    s0.segment(root, demo=True)
    masks = m1.Masks(root)
    masks.baseline(deta=2)
    return masks


@pytest.fixture
def pair(tmp_path):
    return (
        make_case(tmp_path / "case"),
        read_json(EXAMPLES / "m2-graph.json"),
        read_json(EXAMPLES / "m3-labels.json"),
    )


def test_check_examples_read_only_and_evidence_excludes_top5(pair):
    masks, graph, labels = pair
    command = ["check", "--case", str(masks.root), "--graph", str(EXAMPLES / "m2-graph.json")]
    before = set(masks.root.rglob("*"))
    report = execute(parser().parse_args(command))
    assert report["graph_hash"] == digest(graph) == labels["graph_hash"]
    assert report["checked"] == "M2" and report["foreground_voxels"] == 2
    report = execute(parser().parse_args(command + ["--labels", str(EXAMPLES / "m3-labels.json")]))
    assert report["checked"] == "M2+M3" and report["segments"] == 1 and report["demo"]
    assert set(masks.root.rglob("*")) == before

    def label_expert(request):
        assert "top5" not in str(request)
        return {"action": "uncertain", "reason": "模拟证据不足"}

    audit = m4.Audit(masks.root, label_expert=label_expert)
    result = audit.run(graph, labels)
    assert result["unresolved"] == 1 and result["graph_hash"] == digest(graph)
    archived = read_json(audit.out / "versions" / result["case_version"] / "labels.json")
    assert archived == labels


def test_same_graph_version_and_segment_ids_from_another_case_rejected(pair, tmp_path):
    _, graph, labels = pair
    other = make_case(tmp_path / "other", intensity=2)
    # Same mask, segment IDs and g1. Only the frozen TOF and grid ID changed.
    graph["grid_id"] = other.space["grid_id"]
    audit = m4.Audit(other.root)
    with pytest.raises(ValueError, match="graph_hash"):
        audit.run(graph, labels)
    assert not audit.out.exists()
    labels["graph_hash"] = digest(graph)
    assert Case(other, graph, labels).refs()["grid_id"] == other.space["grid_id"]


def test_stale_graph_after_rebuild_cannot_replace_parent(tmp_path):
    root = tmp_path / "demo"
    graph, labels = demo.baseline(root)

    def mismatch(request):
        g, t = demo.rebuild(request)
        t["graph_hash"] = labels["graph_hash"]
        return g, t

    audit = m4.Audit(
        root,
        rules={"max_voxels": {"BA": 10}},
        label_expert=demo.label_expert,
        topology_expert=demo.topology_expert,
        image_expert=demo.image_expert,
        rebuild=mismatch,
    )
    result = audit.run(graph, labels)
    assert result["mask_version"] == graph["mask_version"]
    assert result["graph_hash"] == labels["graph_hash"] and result["unresolved"] == 2
    assert "graph_hash" in read_json(audit.out / "attempts/00002.json")["reason"]


def test_old_demo_is_only_available_for_rules_draft(pair):
    masks, graph, labels = pair
    del labels["graph_hash"]
    with pytest.raises(ValueError, match="graph_hash"):
        Case(masks, graph, labels)
    with pytest.raises(ValueError, match="graph_hash"):
        m4.Audit(masks.root, anatomy=lambda ctx: []).run(graph, labels)
    result = m4.Audit(masks.root).run(graph, labels)
    assert result["status"] == "draft" and "graph_hash" in str(result["blockers"])
    labels["demo"] = False
    with pytest.raises(ValueError, match="graph_hash"):
        m4.Audit(masks.root).run(graph, labels)


@pytest.mark.parametrize("value", [True, "1", None, -0.1, 1.1, float("nan")])
def test_bad_confidence_rejected(pair, value):
    masks, graph, labels = pair
    labels["rows"][0]["confidence"] = value
    with pytest.raises(ValueError, match="confidence"):
        Case(masks, graph, labels)


@pytest.mark.parametrize("fault", ["duplicate", "unsorted", "total", "short", "boolean"])
def test_invalid_top5_rejected(pair, fault):
    masks, graph, labels = pair
    top5 = labels["rows"][0]["top5"]
    if fault == "duplicate":
        top5[-1]["label"] = top5[0]["label"]
    elif fault == "unsorted":
        top5.reverse()
    elif fault == "total":
        top5[0]["probability"] = 0.6
    elif fault == "short":
        top5.pop()
    else:
        top5[0]["probability"] = True
    with pytest.raises(ValueError, match="top5"):
        Case(masks, graph, labels)


def test_malformed_exchange_errors_identify_field(pair, tmp_path):
    masks, graph, labels = pair
    with pytest.raises(ValueError, match="label_version"):
        Case(masks, graph, dict(labels, label_version="  "))
    with pytest.raises(ValueError, match="rows must be an array"):
        Case(masks, graph, dict(labels, rows={}))
    with pytest.raises(ValueError, match="reason"):
        Case(masks, graph, dict(labels, rows=[{"segment_id": "s1"}]))
    with pytest.raises(ValueError, match="nodes"):
        Case(masks, dict(graph, nodes=[None]), labels)
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text('{"rows": [], "rows": ' + json.dumps(labels["rows"]) + "}", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate JSON key"):
        read_json(duplicate)

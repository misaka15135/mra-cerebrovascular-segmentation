"""Regression checks for shared M4 graph snapshots and bounded array hashing."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from benchmarks.m4_audit import fixture, relabel, storage, table
from mra import demo, m1, m4
from mra.common import array_hash, digest, file_hash, read_json
from mra.handoff import Case


@pytest.mark.parametrize("dtype", ["uint8", "float32", ">f4"])
def test_block_hash_matches_original_c_order_for_views(dtype):
    data = np.arange(97 * 91 * 71).astype(dtype).reshape(97, 91, 71)
    for arr in (data, data.T, data[::-1, ::2, :], data[1:-1, :, 2:]):
        arr.flags.writeable = False
        old = hashlib.sha256(str((arr.shape, arr.dtype.str)).encode())
        old.update(arr.tobytes(order="C"))
        assert array_hash(arr) == old.hexdigest()


def test_relabel_reuses_graph_but_validates_new_rows(tmp_path):
    graph = fixture(tmp_path, side=2, length=5)
    masks = m1.Masks(tmp_path)
    parent = Case(masks, graph, table(graph, 2))
    labels = table(graph, 1)
    labels["rows"][1]["reason"] = "改标验证"
    child = parent.with_labels(labels)
    assert child.version == "c_" + digest([graph, labels])
    assert child.version != parent.version
    assert child.voxels is parent.voxels and child.mask is parent.mask and not child.mask.flags.writeable
    assert parent.rows["s1"]["label"] == "Unknown" and child.rows["s1"]["label"] == "BA"
    with pytest.raises(ValueError, match="graph_hash"):
        parent.with_labels(dict(labels, graph_hash="unrelated"))
    with pytest.raises(ValueError, match="segment and label"):
        parent.with_labels(dict(labels, rows=labels["rows"][:-1]))


@pytest.mark.parametrize("copy_only", [False, True])
def test_graph_snapshots_recoverable_with_and_without_links(tmp_path, monkeypatch, copy_only):
    graph = fixture(tmp_path, side=2, length=5)
    original_link = Path.hardlink_to
    attempted, linked = [], []

    def link(path, old):
        attempted.append(path)
        if copy_only:
            raise OSError("hard links unavailable")
        original_link(path, old)
        linked.append(path)

    monkeypatch.setattr(Path, "hardlink_to", link)
    audit = m4.Audit(tmp_path, label_expert=relabel)
    result = audit.run(graph, table(graph, 3))
    snapshots = list((audit.out / "versions").iterdir())
    assert len(snapshots) == 4 and result["unresolved"] == 0
    assert len(attempted) == 3
    assert storage(audit.out)["unique_graph_files"] == 4 - len(linked)
    for folder in snapshots:
        assert file_hash(folder / "graph.json") == result["graph_hash"]
        restored = Case(audit.masks, read_json(folder / "graph.json"), read_json(folder / "labels.json"))
        assert restored.version == folder.name
    replay = m4.Audit.replay(tmp_path, result["run_id"])
    assert replay["history_hash"] == result["history_hash"]


def test_rule_only_and_replay_skip_graph_payload_with_identical_receipts(tmp_path, monkeypatch):
    graph = fixture(tmp_path, side=2, length=4)
    labels = table(graph, 4)
    original = Case.evidence
    has_graph = []

    def evidence(self, *args, **kwargs):
        context = original(self, *args, **kwargs)
        assert np.shares_memory(context["tof"], self.masks.tof)
        has_graph.append("nodes" in context and "segments" in context)
        return context

    def uncertain(ctx):
        # The live callback must get an independent, writable copy.
        ctx["tof"].fill(-1)
        ctx["nodes"].clear()
        ctx["segments"][0]["centerline_ras"].clear()
        return dict(action="uncertain", reason="M3 尚未接入")

    monkeypatch.setattr(Case, "evidence", evidence)
    rules = m4.Audit(tmp_path).run(graph, labels)
    live = m4.Audit(tmp_path, label_expert=uncertain).run(graph, labels)
    replay = m4.Audit.replay(tmp_path, live["run_id"])
    assert has_graph == [False] * 4 + [True] * 4 + [False] * 4
    assert rules["history_hash"] == live["history_hash"] == replay["history_hash"]


@pytest.mark.parametrize("artifact", ["graph.json", "labels.json"])
def test_export_rejects_modified_snapshot(tmp_path, artifact):
    root = tmp_path / "case"
    graph, labels = demo.baseline(root)

    class DamagedAudit(m4.Audit):
        def _export(self, case, *args):
            path = self.out / "versions" / case.version / artifact
            content = read_json(path)
            content["extra"] = "changed"
            path.write_text(json.dumps(content), encoding="utf-8")
            return super()._export(case, *args)

    audit = DamagedAudit(root, label_expert=demo.label_expert)
    with pytest.raises(ValueError, match="frozen"):
        audit.run(graph, labels)
    assert not (audit.out / "export").exists()
    assert read_json(root / "mock/graph.json") == graph

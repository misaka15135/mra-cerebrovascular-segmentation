"""A tiny deterministic I/O fixture. Vessel names and expert replies are scripted."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from nibabel.affines import apply_affine
from scipy import ndimage as ndi

from . import m1, s0
from .common import array_hash, digest, save_nii, write_json
from .m4 import Audit


def phantom(path):
    ras = np.zeros((40, 32, 24), dtype=np.float32)
    for j in (6, 14, 23):
        ras[8:18, j, 10] = 100
    ras[18, 14, 10] = 55  # weak extra voxel
    ras[32, 26, 17] = 90  # isolated speck
    native = ras.transpose(1, 0, 2)[:, ::-1, :]
    affine = np.array([[0, -1, 0, 19], [1, 0, 0, -16], [0, 0, 1.5, -18], [0, 0, 0, 1]])
    save_nii(path, native, affine)


def mock_tables(mask, model, grid_id, mask_version, parent_graph=None, parent_labels=None):
    """One segment per known phantom row. Only for this fixture."""
    nodes, segments, labels = [], [], []
    prior = {r["segment_id"]: r for r in parent_labels["rows"]} if parent_labels else {}
    for sid, j, label in [("A", 5, "Unknown"), ("B", 13, "BA"), ("C", 22, "Unknown")]:
        points = np.argwhere(mask)
        points = points[points[:, 1] == j]
        line = apply_affine(model["ijk_to_ras"], points).tolist()
        start, end = sid + "0", sid + "1"
        nodes.extend([dict(id=start, ras=line[0]), dict(id=end, ras=line[-1])])
        segments.append(dict(id=sid, start=start, end=end, centerline_ras=line, voxels_ijk=points.tolist()))
        labels.append(
            prior.get(
                sid,
                dict(
                    segment_id=sid,
                    label=label,
                    reason="模拟 M3 初标",
                    confidence=0.3 if label == "Unknown" else 0.95,
                ),
            )
        )
    suffix = "2" if parent_graph else "1"
    graph = dict(
        graph_version="g" + suffix,
        grid_id=grid_id,
        mask_version=mask_version,
        mask_hash=array_hash(mask),
        nodes=nodes,
        segments=segments,
        demo=True,
    )
    table = dict(graph_version=graph["graph_version"], label_version="l" + suffix, rows=labels, demo=True)
    if parent_graph:
        graph.update(
            parent_graph_version=parent_graph["graph_version"],
            lineage={s["id"]: [s["id"]] for s in segments},
        )
        table.update(parent_label_version=parent_labels["label_version"])
    table["graph_hash"] = digest(graph)
    return graph, table


def label_expert(context):
    sid = context["issue"]["segment_ids"][0]
    if sid == "A":
        return dict(
            action="relabel",
            segment_id="A",
            label="LM1",
            confidence=0.95,
            reason="模拟回执，按体模预设改标",
        )
    if sid == "C":
        return dict(action="uncertain", reason="模拟回执，证据不足，需人工复核")
    return dict(action="confirmed", reason="模拟回执，支持原标签")


def topology_expert(context):
    return dict(action="repair", operation="去除末端模拟多余体素", reason="模拟回执，末端偏长")


def image_expert(context):
    points = np.argwhere((context["mask"] > 0) & (context["tof"] < 60))
    return dict(negative_ijk=(points + context["start_ijk"]).tolist(), reason="模拟负点提示")


def rebuild(request):
    return mock_tables(
        request["mask"],
        request["model"],
        request["grid_id"],
        request["mask_version"],
        request["parent_graph"],
        request["parent_labels"],
    )


def baseline(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    path = root / "phantom.nii.gz"
    phantom(path)
    s0.prepare(path, root, crop=[[1, 1, 1], [39, 31, 23]])
    s0.segment(root, demo=True)
    masks = m1.Masks(root)
    handoff = masks.baseline(deta=4, expert=m1.demo_expert)
    version = handoff["mask_version"]
    graph, table = mock_tables(masks.load(version), masks.model, handoff["grid_id"], version)
    write_json(root / "mock/graph.json", graph)
    write_json(root / "mock/labels.json", table)
    return graph, table


def run(root):
    graph, table = baseline(root)
    rules = {"max_voxels": {"BA": 10}}
    write_json(Path(root) / "mock/rules.json", rules)
    audit = Audit(
        root,
        rules=rules,
        label_expert=label_expert,
        topology_expert=topology_expert,
        image_expert=image_expert,
        rebuild=rebuild,
        demo=True,
    )
    return audit.run(graph, table)


def run_window(root, source, window=(64, 64, 32)):
    """Exercise native-grid round trips. No anatomical prediction or real M2 graph."""
    root = Path(root)
    if root.exists():
        raise FileExistsError("choose a new folder for the window demo")
    s0.prepare(source, root, center_size=window)
    s0.segment(root, demo=True, tau=0.7)
    masks = m1.Masks(root)
    handoff = masks.baseline(deta=4)
    mask = masks.load(handoff["mask_version"])
    components, _ = ndi.label(mask, structure=ndi.generate_binary_structure(3, 3))
    nodes, segments, rows = [], [], []
    for i, box in enumerate(ndi.find_objects(components), 1):
        pts = np.argwhere(components[box] == i) + [s.start for s in box]
        sid = f"component{i}"
        # Endpoints are placeholders for the exchange format, not a skeleton.
        line = apply_affine(masks.model["ijk_to_ras"], pts[[0, -1]]).tolist()
        nodes.extend([dict(id=sid + "-a", ras=line[0]), dict(id=sid + "-b", ras=line[1])])
        segments.append(
            dict(id=sid, start=sid + "-a", end=sid + "-b", centerline_ras=line, voxels_ijk=pts.tolist())
        )
        rows.append(
            dict(
                segment_id=sid,
                label="Unknown",
                confidence=0,
                reason="窗口演示，连通分量仅用作占位段，尚无真实 M2、M3 结果",
            )
        )
    g = dict(
        graph_version="mock-window",
        grid_id=handoff["grid_id"],
        mask_version=handoff["mask_version"],
        mask_hash=handoff["mask_hash"],
        nodes=nodes,
        segments=segments,
        demo=True,
    )
    t = dict(
        graph_version=g["graph_version"],
        graph_hash=digest(g),
        label_version="unknown",
        rows=rows,
        demo=True,
    )
    write_json(root / "mock/graph.json", g)
    write_json(root / "mock/labels.json", t)
    return Audit(root, demo=True).run(g, t)

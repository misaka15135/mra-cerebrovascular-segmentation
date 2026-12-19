"""Measure M4 alone on reproducible CPU fixtures. Run with python -m benchmarks.m4_audit."""

from __future__ import annotations

import gc
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

import numpy as np

from mra import m1, m4, s0
from mra.common import digest, save_nii


def fixture(root, side=12, length=24):
    """Separated straight lines with one mock segment per connected component."""
    data = np.zeros((length + 2, 3 * side, 3 * side), np.float32)
    nodes, segments = [], []
    for j in range(side):
        for k in range(side):
            y, z = 3 * j + 1, 3 * k + 1
            data[1:-1, y, z] = 1
            sid = f"s{len(segments)}"
            points = [[i, y, z] for i in range(1, length + 1)]
            start, end = sid + "a", sid + "b"
            nodes.extend([dict(id=start, ras=points[0]), dict(id=end, ras=points[-1])])
            segments.append(
                dict(
                    id=sid, start=start, end=end, centerline_ras=[points[0], points[-1]], voxels_ijk=points
                )
            )
    source = root / "fixture.nii"
    save_nii(source, data, np.eye(4))
    s0.prepare(source, root)
    s0.segment(root, demo=True)
    handoff = m1.Masks(root).baseline(deta=2)
    return dict(
        graph_version="g1",
        mask_version=handoff["mask_version"],
        mask_hash=handoff["mask_hash"],
        grid_id=handoff["grid_id"],
        nodes=nodes,
        segments=segments,
        demo=True,
    )


def table(graph, unknown):
    rows = [
        dict(
            segment_id=s["id"], label="Unknown" if i < unknown else "BA", confidence=0.5, reason="synthetic"
        )
        for i, s in enumerate(graph["segments"])
    ]
    return dict(
        graph_version=graph["graph_version"],
        graph_hash=digest(graph),
        label_version="l1",
        rows=rows,
        demo=True,
    )


def relabel(context):
    return dict(
        action="relabel",
        segment_id=context["issue"]["segment_ids"][0],
        label="BA",
        confidence=1,
        reason="synthetic",
    )


def storage(folder):
    """Count logical file lengths, distinguishing multiple names for the same file."""
    seen = set()
    total = unique = graphs = graph_bytes = 0
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        stat = path.stat()
        total += stat.st_size
        identity = (stat.st_dev, stat.st_ino) if stat.st_ino else path
        if identity not in seen:
            seen.add(identity)
            unique += stat.st_size
            if path.name == "graph.json":
                graphs += 1
                graph_bytes += stat.st_size
    return dict(
        logical_bytes=total, unique_bytes=unique, unique_graph_files=graphs, graph_bytes=graph_bytes
    )


def measure(root, graph, unknown, expert):
    labels = table(graph, unknown)
    elapsed, hashes = [], set()
    # Time uninstrumented runs. Trace allocations in an independent fourth run.
    for trace in (False, False, False, True):
        gc.collect()
        if trace:
            tracemalloc.start()
        try:
            start = perf_counter()
            audit = m4.Audit(root, label_expert=expert, demo=True)
            result = audit.run(graph, labels)
            if trace:
                peak = tracemalloc.get_traced_memory()[1]
            else:
                elapsed.append(perf_counter() - start)
        finally:
            if trace:
                tracemalloc.stop()
        hashes.add((result["case_version"], result["history_hash"], result["output_hash"]))
        if (
            result["attempts"] != unknown
            or result["unresolved"] != (unknown if expert is None else 0)
            or len(hashes) != 1
            or result["status"] != "draft"
        ):
            raise RuntimeError("unexpected or inconsistent benchmark result")
        folder = audit.out
        del audit
    return dict(
        seconds=round(median(elapsed), 4),
        python_peak_bytes=peak,
        **storage(folder),
        attempts=result["attempts"],
        unresolved=result["unresolved"],
        history_hash=result["history_hash"],
        output_hash=result["output_hash"],
    )


def main():
    base = Path("outputs")
    base.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=base) as tmp:
        root = Path(tmp)
        graph = fixture(root)
        count = len(graph["segments"])
        report = dict(
            segments=count,
            voxels=sum(len(s["voxels_ijk"]) for s in graph["segments"]),
            no_expert=measure(root, graph, count, None),
            six_labels=measure(root, graph, 6, relabel),
        )
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

"""Validate the M2/M3 exchange and build labelled adjacency without relying on row order."""

from __future__ import annotations

from collections import defaultdict
from copy import copy
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import numpy as np
from nibabel.affines import apply_affine

from .common import array_hash, box_ras, box_slices, canonical_bytes, digest, ijk, read_json


def label_codes():
    """Portable snapshot of Fudan vessel IDs, excluding the old grid reference."""
    codes = read_json(Path(__file__).with_name("label_codes.json"))
    if (
        codes.get("Background") != 0
        or codes.get("Unknown") != 255
        or any(type(value) is not int for value in codes.values())
        or sorted(codes.values()) != [*range(42), 255]
    ):
        raise ValueError("invalid project label codes")
    return codes


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _probability(value):
    # A JSON boolean is a Python int subclass. It cannot stand in for a score.
    return type(value) in (float, int) and 0 <= value <= 1


def _require_fields(obj, fields, where):
    if not isinstance(obj, dict):
        raise ValueError(f"{where} must be an object")
    missing = sorted(set(fields) - obj.keys())
    if missing:
        raise ValueError(f"{where} missing {', '.join(missing)}")


def index(rows, key="id", *, name="rows", fields=()):
    if not isinstance(rows, list):
        raise ValueError(f"{name} must be an array")
    items = {}
    for n, row in enumerate(rows):
        _require_fields(row, (key, *fields), f"{name}[{n}]")
        identifier = row[key]
        if not _text(identifier) or identifier in items:
            raise ValueError(f"{name}[{n}] duplicate or invalid {key}")
        items[identifier] = row
    return items


def _check_top5(candidates, codes, sid):
    if not isinstance(candidates, list) or len(candidates) != 5:
        raise ValueError(f"top5 must contain five candidates for {sid}")
    seen, previous, total = set(), 1, 0
    for row in candidates:
        _require_fields(row, ("label", "probability"), f"top5 for {sid}")
        label, p = row["label"], row["probability"]
        if (
            not _text(label)
            or label not in codes
            or label in ("Background", "Unknown")
            or label in seen
            or not _probability(p)
            or p > previous
        ):
            raise ValueError(f"invalid or unsorted top5 for {sid}")
        seen.add(label)
        previous = p
        total += p
    if total > 1 + 1e-6:
        raise ValueError(f"top5 probabilities exceed one for {sid}")


class Graph:
    """Validated M2 input. The exact graph digest travels with M3 predictions."""

    def __init__(self, masks, graph):
        _require_fields(
            graph, ("grid_id", "mask_version", "mask_hash", "graph_version", "nodes", "segments"), "graph"
        )
        if not _text(graph["graph_version"]) or not _text(graph["mask_version"]):
            raise ValueError("graph_version and mask_version must be nonempty strings")
        self.masks, self.graph = masks, graph
        self.model = masks.model
        self.mask = masks.load(graph["mask_version"])
        if graph["grid_id"] != masks.space["grid_id"] or graph["mask_hash"] != array_hash(self.mask):
            raise ValueError("inconsistent grid or mask")
        self.nodes = index(graph["nodes"], name="nodes", fields=("ras",))
        self.segments = index(
            graph["segments"], name="segments", fields=("start", "end", "centerline_ras", "voxels_ijk")
        )
        self.incident = defaultdict(list)
        self.centres = {}
        self.voxels = {}
        assigned = np.zeros_like(self.mask)
        for node in self.nodes.values():
            self._check_ras([node["ras"]])
        for sid, seg in self.segments.items():
            if not _text(seg["start"]) or not _text(seg["end"]):
                raise ValueError(f"invalid endpoint ID for {sid}")
            self._check_ras(seg["centerline_ras"])
            self.centres[sid] = np.mean(seg["centerline_ras"], axis=0)
            for nid in dict.fromkeys([seg["start"], seg["end"]]):
                if nid not in self.nodes:
                    raise ValueError("missing endpoint")
                self.incident[nid].append(sid)
            pts = ijk(seg["voxels_ijk"], self.mask.shape)
            loc = tuple(pts.T)
            if not len(pts) or assigned[loc].any() or not self.mask[loc].all():
                raise ValueError("empty, overlapping or off-mask voxel mapping")
            assigned[loc] = 1
            self.voxels[sid] = pts
        if (
            not np.array_equal(assigned, self.mask)
            or sum(map(len, self.voxels.values())) != self.mask.sum()
        ):
            raise ValueError("mapping must cover each foreground voxel exactly once")
        self.adjacent = {sid: set() for sid in self.segments}
        for ids in self.incident.values():
            for a, b in combinations(ids, 2):
                self.adjacent[a].add(b)
                self.adjacent[b].add(a)
        encoded = canonical_bytes(graph)
        self.graph_hash = sha256(encoded).hexdigest()
        # Reuse the immutable graph prefix of digest([graph, labels]) on label-only updates.
        self._version_prefix = sha256(b"[")
        self._version_prefix.update(encoded)
        self._version_prefix.update(b",")

    def _check_ras(self, points):
        pts = np.asarray(points)
        if (
            pts.ndim != 2
            or not len(pts)
            or pts.shape[1] != 3
            or pts.dtype.kind not in "iuf"
            or not np.isfinite(pts).all()
        ):
            raise ValueError("invalid RAS points")
        loc = apply_affine(self.model["ras_to_ijk"], pts)
        if (loc < -0.5).any() or (loc > np.array(self.mask.shape) - 0.5).any():
            raise ValueError("RAS coordinate outside model grid")

    def refs(self):
        return dict(
            grid_id=self.graph["grid_id"],
            mask_version=self.graph["mask_version"],
            graph_version=self.graph["graph_version"],
            graph_hash=self.graph_hash,
        )

    def check_source(self):
        handoff = read_json(self.masks.out / "handoff.json")
        self.masks.check_lineage(self.graph["mask_version"], handoff)
        return handoff


class Case(Graph):
    def __init__(self, masks, graph, labels, *, allow_legacy_demo=False):
        super().__init__(masks, graph)
        self.codes = label_codes()
        self._bind_labels(labels, allow_legacy_demo=allow_legacy_demo)

    def with_labels(self, labels):
        """Retain the validated graph and read-only mask. Revalidate every label row."""
        child = copy(self)
        child._bind_labels(labels, allow_legacy_demo=self.legacy_demo)
        return child

    def _bind_labels(self, labels, *, allow_legacy_demo):
        graph = self.graph
        _require_fields(labels, ("graph_version", "label_version", "rows"), "labels")
        if not _text(labels["label_version"]) or labels["graph_version"] != graph["graph_version"]:
            raise ValueError("invalid label_version or mismatched graph_version")
        # Keep pre-hash synthetic fixtures available for draft inspection only.
        self.legacy_demo = (
            allow_legacy_demo
            and "graph_hash" not in labels
            and graph.get("demo") is True
            and labels.get("demo") is True
            and self.masks.initial["demo"] is True
        )
        if not self.legacy_demo and labels.get("graph_hash") != self.graph_hash:
            raise ValueError("labels.graph_hash missing or does not match the M2 graph")
        self.labels = labels
        self.rows = index(labels["rows"], "segment_id", fields=("label", "confidence", "reason"))
        if self.segments.keys() != self.rows.keys():
            raise ValueError("segment and label IDs differ")
        for sid, row in self.rows.items():
            if not _text(row["label"]) or row["label"] not in self.codes or row["label"] == "Background":
                raise ValueError(f"invalid label for {sid}")
            if not _probability(row["confidence"]) or not _text(row["reason"]):
                raise ValueError(f"invalid confidence or reason for {sid}")
            if "top5" in row:
                _check_top5(row["top5"], self.codes, sid)
        state = self._version_prefix.copy()
        state.update(canonical_bytes(labels))
        state.update(b"]")
        self.version = "c_" + state.hexdigest()

    def refs(self):
        return dict(**super().refs(), case_version=self.version, label_version=self.labels["label_version"])

    def anchors(self, targets, threshold):
        nearby = set(targets)
        for _ in range(2):
            nearby = nearby.union(*(self.adjacent[t] for t in nearby))
        centre = np.mean([self.centres[t] for t in targets], axis=0)
        return [
            dict(
                segment_id=t, label=self.rows[t]["label"], offset_ras_mm=(self.centres[t] - centre).tolist()
            )
            for t in sorted(nearby - set(targets))
            if self.rows[t]["label"] != "Unknown" and self.rows[t]["confidence"] >= threshold
        ]

    def evidence(self, issue, threshold, *, include_graph=True):
        box = box_slices(self.model, issue["roi_ras"])
        targets = issue["segment_ids"]
        # Never forward classification candidates attached to an issue or node.
        fields = ("id", "parent", "segment_ids", "node_ids", "roi_ras", "question")
        public_issue = {key: issue[key] for key in fields if key in issue}
        for key in ("support", "counter"):
            if isinstance(issue.get(key), str):
                public_issue[key] = issue[key]
        # Keep ROI views inside M4. Live callbacks receive their own detached copy.
        evidence = dict(
            **self.refs(),
            issue=public_issue,
            anchors=self.anchors(targets, threshold),
            start_ijk=[s.start for s in box],
            model=self.model,
            tof=self.masks.tof[box],
            p0=self.masks.p0[box],
            mask=self.mask[box],
        )
        if not include_graph:
            return evidence
        evidence.update(
            nodes=[dict(id=n["id"], ras=n["ras"]) for n in self.nodes.values()],
            segments=[
                dict(
                    id=sid,
                    start=s["start"],
                    end=s["end"],
                    centerline_ras=s["centerline_ras"],
                    label=self.rows[sid]["label"],
                )
                for sid, s in self.segments.items()
            ],
        )
        return evidence


def rule_issues(case, rules):
    """Configurable screening examples. Rules provide questions, never label changes."""
    margin = rules.get("margin_mm", 2)
    if not np.isfinite(margin) or margin < 0:
        raise ValueError("nonnegative margin required")

    def make(kind, ids, question, evidence, counter, nodes=()):
        lo = np.min([case.voxels[s].min(0) for s in ids], axis=0)
        hi = np.max([case.voxels[s].max(0) for s in ids], axis=0)
        bounds = np.asarray(box_ras(case.model, lo, hi + 1))
        roi = [(bounds[0] - margin).tolist(), (bounds[1] + margin).tolist()]
        return dict(
            id=kind + "-" + digest([sorted(ids), sorted(nodes)])[:16],
            segment_ids=sorted(ids),
            node_ids=list(nodes),
            roi_ras=roi,
            question=question,
            support=evidence,
            counter=counter,
        )

    if not case.segments:
        yield dict(
            id="empty",
            segment_ids=[],
            node_ids=[],
            roi_ras=box_ras(case.model, [0] * 3, case.mask.shape),
            question="前景为空，请检查分割输入",
            support="无可用血管段",
            counter="需复查扫描范围",
        )
        return
    for sid, row in case.rows.items():
        if row["label"] == "Unknown":
            yield make("unknown", [sid], "该段能否明确命名？", row["reason"], "可能存在低对比或正常变异")
        limit = rules.get("max_voxels", {}).get(row["label"])
        if limit is not None and len(case.voxels[sid]) > limit:
            yield make(
                "size",
                [sid],
                "该段是否合并了邻支？",
                f"{len(case.voxels[sid])} > {limit} voxels",
                "分辨率与正常个体差异也会影响体积",
            )
    pairs = {tuple(sorted(pair)) for pair in rules.get("review_pairs", [])}
    for nid, ids in case.incident.items():
        for a, b in combinations(ids, 2):
            names = tuple(sorted(case.rows[s]["label"] for s in (a, b)))
            if names in pairs:
                yield make(
                    "pair",
                    [a, b],
                    "两段的标签和连接关系是否一致？",
                    f"{names} 共享节点 {nid}",
                    "需排除正常交通支或解剖变异",
                    [nid],
                )
    for name, anchor in rules.get("expected_near", {}).items():
        if not any(row["label"] == name for row in case.rows.values()):
            targets = [s for s, row in case.rows.items() if row["label"] == anchor]
            if targets:
                yield make(
                    "missing-" + name,
                    targets,
                    f"邻域内是否漏标 {name}？",
                    f"全图未出现 {name}",
                    "可能存在发育不良或扫描范围不足",
                )

"""Versioned label states and local markup audit; no clinical voxel projection.

Run from the project root with PYTHONPATH=src:
  python -m mra.data.labels --manifest ... --schema ... --output ...
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import platform
from pathlib import Path
import re
import zipfile

IGNORE_INDEX = -100
GRID_RE = re.compile(r"^R\d+C\d+$", re.ASCII)
PREFIX_RE = re.compile(r"^\d+\s*:\s*(.+)$", re.ASCII)


@dataclass(frozen=True)
class LabelState:
    normalized: str
    state: str
    legacy_id: int | None
    model_index: int | None


class LabelSchema:
    def __init__(self, document):
        self.document = document
        self.classes = {c["name"]: c for c in document["classes"]}
        ids = [c["legacy_id"] for c in document["classes"]]
        indices = [c["model_index"] for c in document["classes"] if c["model_index"] is not None]
        if len(self.classes) != len(ids) or len(set(ids)) != len(ids) or any(i <= 0 for i in ids):
            raise ValueError("Semantic names/positive IDs must be unique")
        if sorted(indices) != list(range(len(indices))):
            raise ValueError("Checkpoint output indices must be contiguous and unique")
        self.aliases = document["normalization"]["aliases_after_upper"]
        if any(v not in self.classes for v in self.aliases.values()):
            raise ValueError("Alias must resolve to an explicit canonical class")

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def normalize(self, raw):
        text = "" if raw is None else str(raw).strip()
        match = PREFIX_RE.fullmatch(text)
        if match:
            text = match.group(1).strip()
        text = text.upper()
        return self.aliases.get(text, text)

    def classify(self, raw):
        name = self.normalize(raw)
        if not name:
            return LabelState(name, "unannotated", None, None)
        if name == "__GRID_REF__" or GRID_RE.fullmatch(name):
            return LabelState(name, "grid_reference", None, None)
        spec = self.classes.get(name)
        if spec is None:
            return LabelState(name, "unknown_token", None, None)
        index = spec["model_index"]
        return LabelState(name, "supported" if index is not None else "unsupported_class", spec["legacy_id"], index)

    @property
    def supported_ids(self):
        return {c["legacy_id"] for c in self.classes.values() if c["model_index"] is not None}


def finite_position(point):
    pos = point.get("position")
    return (isinstance(pos, list) and len(pos) == 3 and
            all(isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x) for x in pos))


def markup_states(markup, schema):
    """Preserve source ordering. Hidden/locked points are not discarded.

    Conflicts here mean exact local anchor coordinates, not transformed curve
    intersections. They require review; no cross-node/near-distance inference.
    """
    points = markup.get("controlPoints", [])
    records = []
    by_position = defaultdict(list)
    for i, point in enumerate(points):
        state = schema.classify(point.get("label"))
        valid = point.get("positionStatus") == "defined" and finite_position(point)
        records.append({"point_index": i, "raw_label": point.get("label"), **asdict(state),
                        "position_valid": valid, "position_status": point.get("positionStatus"),
                        "local_anchor_conflict": False})
        if valid and state.legacy_id is not None:
            by_position[tuple(point["position"])].append(i)
    conflicts = []
    for indices in by_position.values():
        labels = {records[i]["legacy_id"] for i in indices}
        if len(labels) > 1:
            conflicts.append({"point_indices": indices, "legacy_ids": sorted(labels)})
            for i in indices:
                records[i]["local_anchor_conflict"] = True
    for rec in records:
        rec["eligible_label_point"] = (rec["state"] == "supported" and rec["position_valid"] and
                                       not rec["local_anchor_conflict"])
    return records, conflicts


def sparse_voxel_targets(shape, observations, supported_ids, valid_region=None):
    """Combine ALREADY aligned integer IJK observations; never align/project here.

    Output target keeps legacy positive IDs (map to model indices downstream).
    -100 means ignored; coverage is a separate boolean array. Observations outside
    a validated region or of unsupported labels never become background.
    Different positive semantic IDs at a voxel make a permanent conflict,
    including a known class that this checkpoint cannot predict. Grid/empty
    states must enter as None, never as their legacy display ID 42.
    Clinical use requires WO-005 transforms and an explicitly frozen projection.
    """
    import numpy as np
    if len(shape) != 3 or any(type(n) is not int or n <= 0 for n in shape):
        raise ValueError("shape must contain three positive integers")
    if not supported_ids or any(type(i) is not int or i <= 0 for i in supported_ids):
        raise ValueError("supported_ids must be positive semantic IDs")
    if valid_region is not None and (valid_region.shape != tuple(shape) or valid_region.dtype != np.bool_):
        raise ValueError("valid_region must be a boolean array of the target shape")
    target = np.full(shape, IGNORE_INDEX, dtype=np.int32)
    coverage = np.zeros(shape, dtype=bool)
    conflicts = np.zeros(shape, dtype=bool)
    observed_ids = np.zeros(shape, dtype=np.int32)
    counts = Counter()
    for index, class_id in observations:
        if len(index) != 3 or any(not isinstance(i, (int, np.integer)) or isinstance(i, (bool, np.bool_)) for i in index):
            raise ValueError("IJK must be integers, never silently rounded")
        ijk = tuple(int(i) for i in index)
        if any(i < 0 or i >= n for i, n in zip(ijk, shape)):
            counts["out_of_bounds"] += 1
            continue
        if valid_region is not None and not valid_region[ijk]:
            counts["outside_valid_region"] += 1
            continue
        semantic_id = (isinstance(class_id, (int, np.integer)) and not isinstance(class_id, (bool, np.bool_))
                       and 0 < class_id <= np.iinfo(np.int32).max)
        if semantic_id and observed_ids[ijk] and observed_ids[ijk] != class_id:
            conflicts[ijk], coverage[ijk], target[ijk] = True, False, IGNORE_INDEX
        if semantic_id and not observed_ids[ijk]:
            observed_ids[ijk] = class_id
        if not semantic_id or class_id not in supported_ids:
            counts["unsupported_or_unannotated"] += 1
            continue
        if conflicts[ijk]:
            continue
        target[ijk], coverage[ijk] = class_id, True
    counts.update(covered_voxels=int(coverage.sum()), conflict_voxels=int(conflicts.sum()))
    return target, coverage, conflicts, dict(counts)


def paired_vtk_member(markup_member, members):
    name = markup_member[:-len("_Name.mrk.json")] + ".vtk"
    return {m.lower(): m for m in members}.get(name.lower())


def polyline_count(data):
    from vtkmodules.vtkIOLegacy import vtkPolyDataReader
    reader = vtkPolyDataReader()
    reader.ReadFromInputStringOn()
    reader.SetInputString(data)
    reader.Update()
    if reader.GetErrorCode():
        raise ValueError(f"VTK reader error {reader.GetErrorCode()}")
    return reader.GetOutput().GetNumberOfLines()


def sha_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit(manifest_path, schema_path, output, root):
    output.mkdir(parents=True, exist_ok=False)  # no silent overwrite of a run
    schema = LabelSchema.load(schema_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    reports, errors = [], []
    totals, unknowns, canonical = Counter(), Counter(), Counter()
    for row in manifest["rows"]:
        if row["format"] != "mrb":
            continue
        try:
            with zipfile.ZipFile(root / row["source_path"]) as bundle:
                members = bundle.namelist()
                for asset in row["assets"]:
                    if asset["role"] != "semantic_markup_candidate":
                        continue
                    payload = bundle.read(asset["path"])
                    markup_list = json.loads(payload).get("markups", [])
                    pair = paired_vtk_member(asset["path"], members)
                    vtk_data = bundle.read(pair) if pair else None
                    line_count = polyline_count(vtk_data) if vtk_data is not None else None
                    paired_count = sum(len(m.get("controlPoints", [])) for m in markup_list)
                    match = line_count == paired_count if line_count is not None else False
                    # Legacy order assumption verified only for single markup node.
                    order_candidate = match and len(markup_list) == 1
                    per_markup = []
                    for mi, markup in enumerate(markup_list):
                        records, conflicts = markup_states(markup, schema)
                        for rec in records:
                            totals[rec["state"]] += 1
                            if rec["state"] == "unknown_token":
                                unknowns[rec["normalized"]] += 1
                            if rec["legacy_id"] is not None:
                                canonical[rec["normalized"]] += 1
                        mask = [r["eligible_label_point"] and order_candidate for r in records]
                        totals["eligible_label_points"] += sum(mask)
                        totals["local_anchor_conflict_groups"] += len(conflicts)
                        per_markup.append({"markup_index": mi, "coordinate_system": markup.get("coordinateSystem"),
                                           "records": records, "eligible_label_point_mask": mask,
                                           "local_anchor_conflicts": conflicts})
                    totals["markup_files"] += 1
                    totals["paired_count_matches"] += int(match)
                    totals["paired_count_mismatches_or_missing"] += int(not match)
                    reports.append({"source_path": row["source_path"], "source_group": row["source_group"],
                                    "declared_split": row["declared_split"], "markup_member": asset["path"],
                                    "markup_sha256": hashlib.sha256(payload).hexdigest(), "vtk_member": pair,
                                    "vtk_sha256": hashlib.sha256(vtk_data).hexdigest() if vtk_data else None,
                                    "polyline_count": line_count, "point_count": paired_count,
                                    "count_matches": match, "ordering_is_candidate_only": order_candidate,
                                    "physical_coverage_status": "pending_WO-005",
                                    "voxel_coverage": None, "markups": per_markup})
        except Exception as exc:
            errors.append({"source_path": row["source_path"], "error": repr(exc)})
    summary = {"schema_version": 1, "label_version": schema.document["label_version"],
               "totals": dict(totals), "canonical_point_counts": dict(sorted(canonical.items())),
               "unknown_tokens": dict(sorted(unknowns.items())), "errors": errors,
               "clinical_voxel_coverage": None, "common38_mapping": None,
               "limitations": ["Counts are assets/anchors, not unique patients, mm coverage or dense GT.",
                               "Do not combine alternative centerline versions as independent cases.",
                               "Matching counts do not prove semantic polyline order or physical alignment.",
                               "Test labels inspected only for schema compatibility; no learned statistics or tuning."]}
    (output / "markup_audit.json").write_text(json.dumps({"schema_version": 1, "rows": reports}, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "implementation.py").write_bytes(Path(__file__).read_bytes())
    (output / "label_schema.json").write_bytes(schema_path.read_bytes())
    (output / "software-lock.txt").write_bytes((root / "environment/requirements-lock.txt").read_bytes())
    run = {"recorded_utc": datetime.now(timezone.utc).isoformat(), "label_version": schema.document["label_version"],
           "python": platform.python_version(), "platform": platform.platform(),
           "patient_split": None, "seed": None, "clinical_accuracy": None,
           "input_manifest_sha256": sha_file(manifest_path), "schema_sha256": sha_file(schema_path),
           "implementation_sha256": sha_file(Path(__file__)),
           "software_lock_sha256": sha_file(root / "environment/requirements-lock.txt"),
           "command": "python -m mra.data.labels --manifest " + str(manifest_path) + " --schema " + str(schema_path) + " --output " + str(output)}
    (output / "run_manifest.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if errors else 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    return audit(args.manifest, args.schema, args.output, args.root)


if __name__ == "__main__":
    raise SystemExit(main())

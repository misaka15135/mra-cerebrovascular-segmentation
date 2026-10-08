"""Conservative curve-derived proxy supervision with explicit coverage.

Only validated geometry may enter. No reference proxy is clinical dense GT.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import numpy as np
from scipy.ndimage import label, generate_binary_structure
from scipy.spatial import cKDTree
from mra.geometry.space import Grid
from mra.data.labels import IGNORE_INDEX, LabelSchema, sha_file


def dense_polyline(points, step_mm):
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2 or not np.isfinite(points).all():
        raise ValueError("Need a finite polyline with at least two points")
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    chunks = [a + (b-a) * np.linspace(0, 1, max(1, int(np.ceil(d/step_mm)))+1)[:-1, None]
              for a, b, d in zip(points[:-1], points[1:], lengths)]
    return np.concatenate([*chunks, points[-1:]]), float(lengths.sum())


def sample_components(volume, grid, points):
    ijk = np.floor(grid.to_ijk(points)+.5).astype(np.int64)
    valid = ((ijk >= 0) & (ijk < np.array(grid.shape))).all(axis=1)
    result = np.zeros(len(points), dtype=np.int32)
    result[valid] = volume[tuple(ijk[valid].T)]
    return result


def visible_in_component(component_volume, grid, seeds, queries, component, step_mm, chunk_size=32768):
    """Nearest-neighbour mask sampling along the full physical seed-to-voxel ray."""
    visible = np.zeros(len(queries), dtype=bool)
    for start in range(0, len(queries), chunk_size):
        a, b = seeds[start:start+chunk_size], queries[start:start+chunk_size]
        max_length = np.linalg.norm(b-a, axis=1).max(initial=0)
        steps = max(1, int(np.ceil(max_length/step_mm)))
        accepted = np.ones(len(a), dtype=bool)
        for fraction in np.linspace(0, 1, steps+1):
            accepted &= sample_components(component_volume, grid, a+(b-a)*fraction) == component
        visible[start:start+len(a)] = accepted
    return visible


def project_curves(mask, grid, references, schema, radii_mm, curve_step_mm=.1, ray_step_mm=.1):
    """References are (world-RAS polyline, raw name) tuples.

    Work only on mask voxels, within the seed component. Distinct semantic
    candidates conflict; unsupported/unknown/empty curves exclude supervision.
    Grid markers contribute no votes. A nearest seed hidden across background
    is conservatively rejected instead of trying alternate seeds/geodesics.
    """
    radii = sorted(set(float(r) for r in radii_mm))
    if (not radii or any(not np.isfinite(r) or r <= 0 for r in radii)
            or not np.isfinite(curve_step_mm) or curve_step_mm <= 0
            or not np.isfinite(ray_step_mm) or ray_step_mm <= 0):
        raise ValueError("Positive finite mm radii and sampling steps required")
    if mask.shape != grid.shape or mask.dtype != np.bool_:
        raise ValueError("Boolean mask and grid shape required")
    components, n_components = label(mask, structure=generate_binary_structure(3, 1))
    mask_ijk = np.argwhere(mask)
    voxel_world = grid.to_world(mask_ijk)
    voxel_components = components[tuple(mask_ijk.T)]
    groups, curve_reports, state_lengths, retained_lengths = defaultdict(list), [], Counter(), Counter()
    for index, (points, raw_label) in enumerate(references):
        state = schema.classify(raw_label)
        samples, length = dense_polyline(points, curve_step_mm)
        state_lengths[state.state] += length
        rec = {"curve_index": index, "normalized": state.normalized, "state": state.state,
               "reference_length_mm": length, "retained": False}
        if state.state == "grid_reference":
            rec["reason"] = "nonanatomical_grid"
        else:
            ids = sample_components(components, grid, samples)
            nonzero = np.unique(ids[ids > 0])
            rec.update(dense_sample_count=len(samples), outside_mask_sample_count=int((ids == 0).sum()),
                       touched_component_ids=nonzero.tolist())
            if not len(nonzero) or np.any(ids == 0): rec["reason"] = "samples_outside_mask"
            elif len(nonzero) != 1: rec["reason"] = "curve_spans_components"
            elif length <= 0: rec["reason"] = "zero_length"
            else:
                tag = state.legacy_id if state.legacy_id is not None else -1
                groups[(int(nonzero[0]), tag)].append(samples)
                rec.update(retained=True, component=int(nonzero[0]), vote_id=tag)
                retained_lengths[state.state] += length
            if not rec["retained"]:
                # Bad geometry never yields a positive label. Its valid portions
                # still veto neighbours, so rejecting a curve cannot silently
                # hand those voxels to a different named vessel.
                for component in nonzero:
                    groups[(int(component), -1)].append(samples[ids == component])
                rec["exclusion_seed_count"] = int((ids > 0).sum())
        curve_reports.append(rec)
    outcomes = [{"radius_mm": radius, "first_tag": np.zeros(len(mask_ijk), dtype=np.int16),
                 "conflict": np.zeros(len(mask_ijk), dtype=bool),
                 "excluded": np.zeros(len(mask_ijk), dtype=bool)} for radius in radii]
    rejected_rays, accepted_rays = 0, 0
    component_indices = {c: np.flatnonzero(voxel_components == c) for c, _ in groups}
    for (component, tag), blocks in sorted(groups.items()):
        # Stable point set avoids dependence on the ordering of source curves.
        seeds = np.unique(np.concatenate(blocks), axis=0)
        tree = cKDTree(seeds)
        candidates = component_indices[component]
        distances, nearest = tree.query(voxel_world[candidates], distance_upper_bound=max(radii)+1e-12)
        within = np.isfinite(distances)
        selected = candidates[within]
        d = distances[within]
        sight = visible_in_component(components, grid, seeds[nearest[within]], voxel_world[selected],
                                     component, min(ray_step_mm, np.linalg.norm(grid.affine_ras[:3, :3], axis=0).min()/2))
        rejected_rays += int((~sight).sum()); accepted_rays += int(sight.sum())
        for result in outcomes:
            hits = selected[sight & (d <= result["radius_mm"]+1e-12)]
            old = result["first_tag"][hits]
            result["conflict"][hits] |= (old != 0) & (old != tag)
            result["first_tag"][hits[old == 0]] = tag
            if tag not in schema.supported_ids: result["excluded"][hits] = True
    summaries = []
    for result in outcomes:
        coverage = (result["first_tag"] > 0) & ~result["conflict"] & ~result["excluded"]
        targets = np.full(len(mask_ijk), IGNORE_INDEX, dtype=np.int16)
        targets[coverage] = result["first_tag"][coverage]
        result.update(target=targets, coverage=coverage)
        unique, counts = np.unique(targets[coverage], return_counts=True)
        summaries.append({"radius_mm": result["radius_mm"], "covered_voxels": int(coverage.sum()),
                          "coverage_fraction_of_mask": float(coverage.mean()) if len(coverage) else None,
                          "conflict_voxels": int(result["conflict"].sum()),
                          "excluded_by_uncertain_reference_voxels": int(result["excluded"].sum()),
                          "uncovered_voxels": int((~coverage).sum()),
                          "positive_legacy_id_counts": {str(i): int(n) for i, n in zip(unique, counts)}})
    report = {"mask_voxels": len(mask_ijk), "mask_components_6": n_components,
              "curve_count": len(curve_reports), "retained_curve_count": sum(r["retained"] for r in curve_reports),
              "reference_polyline_length_by_state_mm": dict(state_lengths),
              "retained_polyline_length_by_state_mm": dict(retained_lengths),
              "rejected_nearest_seed_rays_at_max_radius": rejected_rays,
              "accepted_nearest_seed_rays_at_max_radius": accepted_rays,
              "max_dense_sample_distance_overestimate_mm": curve_step_mm/2,
              "radius_sensitivity": summaries, "curves": curve_reports,
              "clinical_accuracy": None, "primary_radius_mm": None,
              "training_ready": False,
              "curve_review_required": any(not r["retained"] and r["state"] != "grid_reference" for r in curve_reports),
              "limitations": ["Proxy reference only; no expert dense truth or accuracy claim.",
                              "Polyline length sums can overlap; not unique vascular length.",
                              "Component+sampled ray guard is not a continuous geodesic guarantee.",
                              "Rejecting only nearest blocked seed can reduce coverage.",
                              "Rejected curves require review before training; do not hide them in background."]}
    return mask_ijk, outcomes, report


def run(args):
    import nibabel as nib
    import nrrd
    from mra.geometry.space import align_labels_to_grid
    from mra.data.extract import SceneBundle
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    if (policy["mask_connectivity"] != 6 or policy["automatic_background_supervision"]
            or policy["primary_radius_mm"] is not None):
        raise ValueError("Only the frozen exploratory proxy policy is supported")
    source = args.validated_case
    alignment = json.loads((source / "report.json").read_text(encoding="utf-8"))
    provenance = json.loads((source / "run_manifest.json").read_text(encoding="utf-8"))
    if alignment["status"] != "passed" or not all(alignment["checks"].values()):
        raise ValueError("Need passed per-case geometry validation")
    schema = LabelSchema.load(args.schema)
    if sha_file(args.schema) != provenance["label_schema_sha256"]:
        raise ValueError("Label schema changed since case geometry validation")
    bundle_path = args.root / alignment["bundle"]
    if sha_file(bundle_path) != provenance["bundle_sha256"]: raise ValueError("Source MRB changed")
    members = list(alignment["parent_transforms"])
    model_member = next(m for m in members if m.endswith(".vtk"))
    markup_member = next(m for m in members if m.endswith(".mrk.json"))
    command = provenance["command"]
    mask_member = command[command.index("--mask-member")+1]
    with SceneBundle(bundle_path) as scene:
        points, curves, model_sha = scene.model(model_member)
        if model_sha != provenance["model_sha256"]: raise ValueError("Source model changed")
        payload = scene.zip.read(markup_member)
        import hashlib
        if hashlib.sha256(payload).hexdigest() != provenance["markup_sha256"]: raise ValueError("Source markup changed")
        markup = json.loads(payload)["markups"][0]
        cps = markup["controlPoints"]
        if len(cps) != len(curves): raise ValueError("Curve/markup correspondence changed")
        references = [(points[c], cp.get("label")) for c, cp in zip(curves, cps)]
        source_mask_grid = scene.grid(mask_member)
        if not np.allclose(source_mask_grid.affine_ras, alignment["mask_grid"]["ijk_to_world_ras_mm"], atol=1e-10, rtol=0):
            raise ValueError("Source mask grid changed")
    image = nib.load(source / "aligned_mask.nii.gz")
    grid = Grid(tuple(alignment["image_grid"]["shape"]), alignment["image_grid"]["ijk_to_world_ras_mm"])
    if (image.shape != grid.shape or image.header.get_xyzt_units()[0] != "mm"
            or not np.allclose(image.affine, grid.affine_ras, atol=1e-5, rtol=0)):
        raise ValueError("Exported mask metadata changed")
    mask = np.asarray(image.dataobj) > 0
    if int(mask.sum()) != alignment["mask_voxels"]: raise ValueError("Mask voxel count changed")
    raw_mask = source / "selected_members" / Path(mask_member).name
    if sha_file(raw_mask) != provenance["mask_member_sha256"]: raise ValueError("Cached source mask changed")
    original, _ = nrrd.read(str(raw_mask), index_order="F")
    if original.shape != source_mask_grid.shape: raise ValueError("Pilot requires explicit 3D mask axes")
    expected = align_labels_to_grid(original > 0, source_mask_grid, grid)
    if not np.array_equal(mask, expected): raise ValueError("Exported mask payload changed")
    del original, expected
    args.output.mkdir(parents=True, exist_ok=False)
    ijk, results, report = project_curves(mask, grid, references, schema, policy["radii_mm"],
                          policy["max_curve_sample_step_mm"], policy["ray_sample_step_mm"])
    report.update(policy_version=policy["policy_version"], label_version=schema.document["label_version"],
                  source_geometry_report=str(source / "report.json"), grid=grid.as_dict())
    for result in results:
        token = str(result["radius_mm"]).replace(".", "p")
        for key, dtype, fill in [("target", np.int16, IGNORE_INDEX), ("coverage", np.uint8, 0), ("conflict", np.uint8, 0)]:
            array = np.full(grid.shape, fill, dtype=dtype)
            array[tuple(ijk.T)] = result[key]
            out = nib.Nifti1Image(array, grid.affine_ras); out.header.set_xyzt_units("mm"); out.set_sform(grid.affine_ras, code=1)
            nib.save(out, args.output / f"radius_{token}mm_{key}.nii.gz")
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    files = {"projection.py": Path(__file__), "labels.py": args.root / "src/mra/data/labels.py",
             "space.py": args.root / "src/mra/geometry/space.py", "extract.py": args.root / "src/mra/data/extract.py",
             "label_schema.json": args.schema, "policy.json": args.policy,
             "software-lock.txt": args.root / "environment/requirements-lock.txt"}
    for name, path in files.items(): (args.output / name).write_bytes(path.read_bytes())
    record = {"recorded_utc": datetime.now(timezone.utc).isoformat(), "command": [sys.executable, *sys.argv],
              "input_hashes": {"bundle": provenance["bundle_sha256"], "geometry_report": sha_file(source / "report.json"),
                               "geometry_manifest": sha_file(source / "run_manifest.json"), "aligned_mask": sha_file(source / "aligned_mask.nii.gz")},
              "snapshot_hashes": {name: sha_file(path) for name, path in files.items()},
              "patient_split": None, "seed": None, "model_weights": None, "clinical_accuracy": None,
              "label_version": schema.document["label_version"], "policy_version": policy["policy_version"]}
    (args.output / "run_manifest.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "curves"}, ensure_ascii=False, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--validated-case", type=Path, required=True)
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    return run(parser.parse_args())


if __name__ == "__main__": raise SystemExit(main())

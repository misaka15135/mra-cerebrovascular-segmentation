"""Read-only MRB geometry inventory and bounded single-case alignment probe.

Only named mask members are materialized; no full scene extraction or image
resize. Nonlinear/external parent transforms are refused pending Slicer adapter.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
import numpy as np
import nrrd
from mra.geometry.space import (Grid, checked_affine, grid_from_nrrd, points_to_ras,
                                grid_from_nifti, integer_crop_offset, align_labels_to_grid, sample_nearest)
from mra.data.labels import LabelSchema, sha_file


class UnsupportedTransform(ValueError):
    pass


def references(node, role):
    refs = []
    for section in node.get("references", "").split(";"):
        if ":" in section:
            key, value = section.split(":", 1)
            if key == role and value:
                refs.extend(value.split())
    if role == "transform" and node.get("transformNodeRef"):
        refs.append(node.get("transformNodeRef"))
    return list(dict.fromkeys(refs))


def parent_to_world(node, nodes, visited=None):
    parents = references(node, "transform")
    if not parents:
        return np.eye(4)
    if len(parents) != 1:
        raise UnsupportedTransform("Multiple parent transform references")
    parent_id = parents[0]
    visited = set() if visited is None else set(visited)
    if parent_id in visited or parent_id not in nodes:
        raise UnsupportedTransform("Cyclic or missing parent transform")
    visited.add(parent_id)
    parent = nodes[parent_id]
    if references(parent, "storage") or parent.get("readWriteAsTransformToParent") is not None:
        raise UnsupportedTransform("External/legacy parent transform needs Slicer adapter verification")
    forward = parent.get("matrixTransformToParent")
    inverse = parent.get("matrixTransformFromParent")
    # Only explicit linear MRML matrices; external H5/grid/BSpline not ignored.
    if parent.tag != "LinearTransform" or (forward is None and inverse is None):
        raise UnsupportedTransform(f"Unsupported attached transform {parent_id}: {parent.tag}")
    if forward is not None and inverse is not None:
        raise UnsupportedTransform("Ambiguous transform matrix direction")
    local = checked_affine(np.array([float(v) for v in (forward or inverse).split()]).reshape(4, 4))
    if inverse is not None:
        local = np.linalg.inv(local)
    return parent_to_world(parent, nodes, visited) @ local


def safe_member(member):
    member = member.replace("\\", "/")
    path = PurePosixPath(member)
    if path.is_absolute() or ".." in path.parts or ":" in member or not path.parts:
        raise ValueError("Unsafe archive member")
    return str(path)


class SceneBundle:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        try:
            members = self.zip.namelist()
            if len(set(members)) != len(members):
                raise ValueError("Duplicate archive member names")
            scenes = [p for p in members if p.endswith(".mrml")]
            if len(scenes) != 1:
                raise ValueError("Expected exactly one MRML scene")
            self.scene_member = scenes[0]
            self.scene_bytes = self.zip.read(self.scene_member)
            scene_nodes = [n for n in ET.fromstring(self.scene_bytes) if n.get("id")]
            self.nodes = {n.get("id"): n for n in scene_nodes}
            if len(self.nodes) != len(scene_nodes): raise ValueError("Duplicate MRML node IDs")
        except Exception:
            self.zip.close()
            raise

    def __enter__(self): return self
    def __exit__(self, *args): self.zip.close()

    def storage_member(self, storage):
        name = storage.get("fileName", "").replace("\\", "/")
        return safe_member(posixpath.normpath(posixpath.join(posixpath.dirname(self.scene_member), name)))

    def node_for_member(self, member):
        storage_ids = {i for i, n in self.nodes.items() if n.get("fileName") and self.storage_member(n) == member}
        linked = [n for n in self.nodes.values() if any(i in storage_ids for i in references(n, "storage"))]
        if len(linked) != 1:
            raise ValueError(f"Member must map to one scene node, got {len(linked)}: {member}")
        return linked[0]

    def transform(self, member):
        return parent_to_world(self.node_for_member(member), self.nodes)

    def header(self, member):
        with self.zip.open(safe_member(member)) as stream:
            return nrrd.read_header(stream)

    def grid(self, member):
        return grid_from_nrrd(self.header(member), self.transform(member), assume_slicer_mm=True)

    def extract_member(self, member, destination):
        member = safe_member(member)
        destination = destination.resolve()
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / Path(member).name
        if target.exists():
            raise FileExistsError(target)
        with self.zip.open(member) as source, target.open("xb") as out:
            shutil.copyfileobj(source, out)
        return target

    def model(self, member):
        from vtkmodules.vtkIOLegacy import vtkPolyDataReader
        from vtkmodules.util.numpy_support import vtk_to_numpy
        data = self.zip.read(safe_member(member))
        header_space = re.search(rb"SPACE=(LPS|RAS)", data.split(b"\n", 3)[1])
        if not header_space:
            raise ValueError("VTK header lacks explicit coordinate convention")
        space = header_space.group(1).decode("ascii")
        node = self.node_for_member(member)
        storage = self.nodes[references(node, "storage")[0]]
        if storage.get("coordinateSystem") != space:
            raise ValueError("VTK and MRML storage coordinate conventions disagree")
        reader = vtkPolyDataReader(); reader.ReadFromInputStringOn(); reader.SetInputString(data); reader.Update()
        mesh = reader.GetOutput()
        if reader.GetErrorCode() or mesh.GetPoints() is None:
            raise ValueError("VTK read failed")
        points = points_to_ras(vtk_to_numpy(mesh.GetPoints().GetData()), space, self.transform(member))
        offsets = vtk_to_numpy(mesh.GetLines().GetOffsetsArray())
        connectivity = vtk_to_numpy(mesh.GetLines().GetConnectivityArray())
        curves = [connectivity[a:b].copy() for a, b in zip(offsets[:-1], offsets[1:])]
        if any(len(c) < 2 for c in curves):
            raise ValueError("Polyline contains fewer than two points")
        return points, curves, hashlib.sha256(data).hexdigest()


def inventory(manifest_path, output, root):
    output.mkdir(parents=True, exist_ok=False)
    rows, counts, errors = [], Counter(), []
    for row in json.loads(manifest_path.read_text(encoding="utf-8"))["rows"]:
        if row["format"] != "mrb":
            import nibabel as nib
            rec = {"role": "nifti_image_candidate", "parent_refs": None}
            try:
                image = nib.load(root / row["source_path"])
                rec.update(stored_shape=list(image.shape), units=image.header.get_xyzt_units()[0],
                           sform_code=int(image.header["sform_code"]), qform_code=int(image.header["qform_code"]))
                rec.update(grid=grid_from_nifti(image).as_dict(), status="metadata_resolved")
            except (ValueError, OSError) as exc:
                rec.update(status="requires_review", reason=str(exc))
            counts[rec["status"]] += 1
            rows.append({"source_path": row["source_path"], "format": "nifti", "assets": [rec]})
            continue
        try:
            with SceneBundle(root / row["source_path"]) as scene:
                assets = []
                for asset in row["assets"]:
                    if asset["role"] not in {"tof_image_candidate", "vessel_mask_candidate", "centerline_candidate", "semantic_markup_candidate"}: continue
                    rec = {"member": asset["path"], "role": asset["role"]}
                    try:
                        node = scene.node_for_member(asset["path"])
                        parent = scene.transform(asset["path"])
                        rec.update(node_id=node.get("id"), parent_refs=references(node, "transform"), parent_ras_to_world=parent.tolist())
                        if asset["path"].endswith(".nrrd"):
                            rec["grid"] = scene.grid(asset["path"]).as_dict()
                            rec["units_policy"] = "Slicer MRB mm if NRRD units absent"
                        rec["status"] = "metadata_resolved"
                    except (ValueError, KeyError, TypeError) as exc:
                        rec.update(status="requires_review", reason=str(exc))
                    counts[rec["status"]] += 1
                    assets.append(rec)
                rows.append({"source_path": row["source_path"], "format": "mrb", "scene_sha256": hashlib.sha256(scene.scene_bytes).hexdigest(), "assets": assets})
        except Exception as exc: errors.append({"source_path": row["source_path"], "error": repr(exc)})
    summary = {"mrb_bundles": sum(r["format"] == "mrb" for r in rows), "nifti_images": sum(r["format"] == "nifti" for r in rows),
               "asset_statuses": dict(counts), "errors": errors,
               "scope": "metadata only; alignment/curve order/patient identity not established for all cases"}
    (output / "inventory.json").write_text(json.dumps({"schema_version": 1, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    record_run(output, root, {"manifest_sha256": sha_file(manifest_path), "clinical_accuracy": None})
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return int(bool(errors))


def record_run(output, root, details):
    (output / "extract.py").write_bytes(Path(__file__).read_bytes())
    space = root / "src/mra/geometry/space.py"
    (output / "space.py").write_bytes(space.read_bytes())
    labels = root / "src/mra/data/labels.py"
    (output / "labels.py").write_bytes(labels.read_bytes())
    lock = root / "environment/requirements-lock.txt"
    (output / "software-lock.txt").write_bytes(lock.read_bytes())
    record = {"recorded_utc": datetime.now(timezone.utc).isoformat(), "command": [sys.executable, *sys.argv],
              "source_hashes": {"extract.py": sha_file(Path(__file__)), "space.py": sha_file(space), "labels.py": sha_file(labels), "software-lock.txt": sha_file(lock)},
              "seed": None, "patient_split": None, **details}
    (output / "run_manifest.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


def validate(args):
    import nibabel as nib
    from scipy.spatial import cKDTree
    args.output.mkdir(parents=True, exist_ok=False)
    schema = LabelSchema.load(args.schema)
    with SceneBundle(args.bundle) as scene:
        image_grid, mask_grid = scene.grid(args.image_member), scene.grid(args.mask_member)
        path = scene.extract_member(args.mask_member, args.output / "selected_members")
        data, header = nrrd.read(str(path), index_order="F")
        # Singleton list/layer axis is explicit; never squeeze spatial singleton axes.
        dirs = np.asarray(header["space directions"], dtype=float)
        for axis in reversed(np.flatnonzero(~np.isfinite(dirs).all(axis=1))): data = np.squeeze(data, axis=int(axis))
        if data.shape != mask_grid.shape: raise ValueError("NRRD F-order shape mismatch")
        if data.dtype.kind not in "biu": raise ValueError("Mask must be categorical")
        mask = data > 0
        aligned = align_labels_to_grid(mask, mask_grid, image_grid)
        points, curves, model_hash = scene.model(args.model_member)
        markup_bytes = scene.zip.read(args.markup_member)
        markups = json.loads(markup_bytes)["markups"]
        if len(markups) != 1: raise ValueError("Need exactly one paired markup node")
        markup = markups[0]; cps = markup["controlPoints"]
        if len(cps) != len(curves): raise ValueError("Polyline/markup counts differ")
        if any(p.get("positionStatus") != "defined" for p in cps): raise ValueError("Undefined markup anchor")
        anchors = points_to_ras([p["position"] for p in cps], markup["coordinateSystem"], scene.transform(args.markup_member))
        own_distances = np.array([cKDTree(points[ids]).query(anchor)[0] for ids, anchor in zip(curves, anchors)])
        eligible_curves = [ids for ids, cp in zip(curves, cps) if schema.classify(cp.get("label")).state == "supported"]
        eligible_points = points[np.unique(np.concatenate(eligible_curves))]
        original_values, original_valid = sample_nearest(mask, mask_grid, eligible_points)
        aligned_values, aligned_valid = sample_nearest(aligned, image_grid, eligible_points)
        outside = ~original_valid
        count = int(mask.sum()); aligned_count = int(aligned.sum())
        image_roundtrip = image_grid.to_world(image_grid.to_ijk(eligible_points))
        crop = integer_crop_offset(mask_grid, image_grid)
        # Diagnostic ratios only: not clinical segmentation/name accuracy.
        report = {"scope": "single-case physical alignment diagnostic only", "clinical_accuracy": None,
                  "bundle": str(args.bundle), "image_grid": image_grid.as_dict(), "mask_grid": mask_grid.as_dict(),
                  "crop_offset_in_image_ijk": crop.tolist() if crop is not None else None,
                  "mask_voxels": count, "aligned_mask_voxels": aligned_count,
                  "supported_curve_count": len(eligible_curves), "unique_supported_curve_points": len(eligible_points),
                  "anchor_to_paired_curve_max_mm": float(own_distances.max()),
                  "anchor_to_paired_curve_p95_mm": float(np.percentile(own_distances, 95)),
                  "roundtrip_max_mm": float(np.linalg.norm(image_roundtrip-eligible_points, axis=1).max()),
                  "supported_points_inside_mask_grid_ratio": float(original_valid.mean()),
                  "supported_points_in_mask_ratio": float(original_values.mean()),
                  "aligned_sampling_agrees": bool(np.array_equal(original_values, aligned_values)),
                  "mask_crop_loses_voxels": count != aligned_count,
                  "parent_transforms": {m: scene.transform(m).tolist() for m in [args.image_member,args.mask_member,args.model_member,args.markup_member]},
                  "limitations": ["Names not clinically reviewed; anchor proximity validates pairing geometry only.", "One case does not validate every bundle, transform or patient split."]}
        if args.slicer_report:
            ref = json.loads(args.slicer_report.read_text(encoding="utf-8"))
            vol = next(v for v in ref["volumes"] if v["name"] == Path(args.image_member).stem)
            report["slicer_ijk_to_ras_max_difference"] = float(np.abs(image_grid.affine_ras - np.array(vol["ijk_to_ras"])).max())
        report["checks"] = {"anchor_pairing": report["anchor_to_paired_curve_max_mm"] < .001,
                            "roundtrip": report["roundtrip_max_mm"] < 1e-6,
                            "nonempty_mask": count > 0, "no_crop_loss": not report["mask_crop_loses_voxels"],
                            "same_mask_sampling": report["aligned_sampling_agrees"],
                            "supported_curves_in_bounds": not bool(outside.any()),
                            "supported_curve_points_in_mask": bool(original_values.all())}
        if args.slicer_report: report["checks"]["matches_slicer"] = report["slicer_ijk_to_ras_max_difference"] < 1e-5
        report["status"] = "passed" if all(report["checks"].values()) else "requires_review"
        image = nib.Nifti1Image(aligned.astype(np.uint8), image_grid.affine_ras)
        image.header.set_xyzt_units("mm")
        image.set_sform(image_grid.affine_ras, code=1)
        nib.save(image, args.output / "aligned_mask.nii.gz")
        np.savez_compressed(args.output / "paired_centerlines.npz", points_ras_mm=points,
                            offsets=np.r_[0, np.cumsum([len(c) for c in curves])], connectivity=np.concatenate(curves))
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        (args.output / "label_schema.json").write_bytes(args.schema.read_bytes())
        record_run(args.output, args.root, {"bundle_sha256": sha_file(args.bundle), "model_sha256": model_hash,
                    "mask_member_sha256": sha_file(path), "scene_sha256": hashlib.sha256(scene.scene_bytes).hexdigest(),
                    "markup_sha256": hashlib.sha256(markup_bytes).hexdigest(), "label_schema_sha256": sha_file(args.schema),
                    "clinical_accuracy": None, "label_version": schema.document["label_version"]})
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return int(report["status"] != "passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["inventory", "validate"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--schema", type=Path)
    parser.add_argument("--slicer-report", type=Path)
    for name in ["image", "mask", "model", "markup"]: parser.add_argument(f"--{name}-member")
    args = parser.parse_args()
    if args.mode == "inventory":
        if args.manifest is None: parser.error("inventory needs --manifest")
        return inventory(args.manifest, args.output, args.root)
    if any(getattr(args, n) is None for n in ["bundle", "schema", "image_member", "mask_member", "model_member", "markup_member"]):
        parser.error("validate needs bundle/schema and all four members")
    return validate(args)


if __name__ == "__main__": raise SystemExit(main())

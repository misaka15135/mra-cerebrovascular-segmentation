"""Inventory original local assets without extracting full scenes or assigning patients.

NRRD header+ZIP CRC are fast source fingerprints, not cryptographic patient IDs.
Matching basenames are additionally checked using whole-bundle SHA256.
"""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/WO-003/initial"

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for data in iter(lambda: f.read(4*1024*1024), b""):
            h.update(data)
    return h.hexdigest()

def header(z, member):
    with z.open(member) as f:
        lines = []
        for _ in range(2048):
            line = f.readline(8192)
            if not line.strip():
                break
            lines.append(line.decode("utf-8", errors="replace").strip())
    fields = {}
    for line in lines:
        if ":" in line and not line.startswith("#"):
            key, value = line.split(":", 1)
            fields[key] = value.strip()
    return fields

def role(name, fields=None):
    lower = Path(name).name.lower()
    if fields and fields.get("sizes") == "1 1 1":
        return "empty_placeholder"
    if lower in {"interptof.nrrd", "tof.nrrd"}:
        return "tof_image_candidate"
    if lower in {"tofseg.seg.nrrd", "tof_int_seg.nrrd"}:
        return "vessel_mask_candidate"
    if lower in {"newvesnet.vtk", "vn_skel.vtk", "vn_vmtk.vtk", "orivesnet.vtk"}:
        return "centerline_candidate"
    if lower.endswith("_name.mrk.json"):
        return "semantic_markup_candidate"
    if lower.endswith((".nrrd", ".vtk", ".mrk.json")):
        return "other_scene_asset"
    return None

def inspect(path, source):
    row = {"source_path": path.relative_to(ROOT).as_posix(), "source_group": source,
           "case_name": path.stem if path.suffix == ".mrb" else path.name.removesuffix(".nii.gz"), "bytes": path.stat().st_size, "format": "mrb" if path.suffix == ".mrb" else "nifti",
           "patient_group": None, "patient_identity_status": "unverified",
           "split_status": "not_frozen", "declared_split": "test" if "4tst" in source else "train" if "4train" in source else None,
           "assets": [], "warnings": []}
    if path.suffix != ".mrb":
        row["source_sha256"] = sha(path)
        row["warnings"].append("Unlabeled image candidate; inspect NIfTI header in WO-005")
        return row
    try:
        with zipfile.ZipFile(path) as z:
            for m in z.infolist():
                if m.filename.endswith((".nrrd", ".vtk", ".mrk.json")):
                    fields = header(z, m) if m.filename.endswith(".nrrd") else None
                    kind = role(m.filename, fields)
                    asset = {"path": m.filename, "role": kind, "bytes": m.file_size, "zip_crc32": f"{m.CRC:08x}"}
                    if fields:
                        asset["header"] = {k: fields.get(k) for k in ["type", "dimension", "sizes", "space", "space directions", "space origin", "kinds", "encoding"]}
                    if kind == "semantic_markup_candidate":
                        data = z.read(m)
                        asset["sha256"] = hashlib.sha256(data).hexdigest()
                        parsed = json.loads(data)
                        asset["coordinate_systems"] = sorted({str(x.get("coordinateSystem")) for x in parsed.get("markups", [])})
                        asset["point_count"] = sum(len(x.get("controlPoints", [])) for x in parsed.get("markups", []))
                    row["assets"].append(asset)
            row["scene_files"] = [m.filename for m in z.infolist() if m.filename.endswith(".mrml")]
    except (zipfile.BadZipFile, OSError, ValueError) as e:
        row["warnings"].append("Unreadable bundle/metadata: " + repr(e))
    if not any(x["role"] == "tof_image_candidate" for x in row["assets"]):
        row["warnings"].append("No canonical TOF filename; needs role review")
    row["warnings"].append("Asset roles are candidates; MRML parent transforms and semantic coverage pending")
    return row

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for directory in [ROOT / "Fudan82_usable", ROOT / "Data0713_116/label_data4train", ROOT / "Data0713_116/label_data4tst", ROOT / "Data0713_116/onlytof_data"]:
        source = directory.relative_to(ROOT).as_posix()
        for path in sorted(directory.rglob("*")):
            if path.is_file() and (path.suffix == ".mrb" or path.name.endswith(".nii.gz")):
                rows.append(inspect(path, source))
    byname = defaultdict(list)
    for row in rows:
        if row["format"] == "mrb":
            byname[row["case_name"]].append(row)
    duplicates = []
    for name, matches in byname.items():
        if len(matches) < 2:
            continue
        for row in matches:
            row["source_sha256"] = sha(ROOT / row["source_path"])
        identical = len({row["source_sha256"] for row in matches}) == 1
        duplicates.append({"name": name, "paths": [r["source_path"] for r in matches], "whole_bundle_identical": identical})
        for row in matches:
            row["duplicate_candidate_group"] = name
            row["warnings"].append("Exact bundle duplicate" if identical else "Same name, different bundle; image/patient identity needs review")
    counts = Counter(r["source_group"] + ":" + r["format"] for r in rows)
    summary = {"schema_version": 1, "assets": len(rows), "counts": dict(counts),
               "duplicate_basename_groups": len(duplicates), "exact_duplicate_groups": sum(x["whole_bundle_identical"] for x in duplicates),
               "known_patient_count": None, "split_frozen": False,
               "scope": "asset-level inventory and fingerprint audit only; patient IDs/labels/transforms remain unverified"}
    (OUT / "manifest.json").write_text(json.dumps({"schema_version": 1, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "duplicates.json").write_text(json.dumps(duplicates, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)

if __name__ == "__main__":
    main()

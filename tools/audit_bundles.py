"""Inspect ZIP names and NRRD/markup metadata without extracting full volumes."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/audit/2026-10-09"

def inspect(path):
    row = {"path": path.relative_to(ROOT).as_posix(), "members": []}
    with zipfile.ZipFile(path) as z:
        for item in z.infolist():
            name = item.filename
            if name.endswith((".nrrd", ".vtk", ".vtp", ".mrk.json")):
                member = {"name": name, "bytes": item.file_size, "crc32": item.CRC}
                if name.endswith(".nrrd"):
                    with z.open(item) as f:
                        # Read header only, until blank line; NRRD payload can be very large.
                        lines = []
                        for _ in range(2048):
                            line = f.readline(4096)
                            if not line.strip():
                                break
                            lines.append(line.decode("utf-8", errors="replace").strip())
                    member["header"] = lines
                if name.endswith(".mrk.json"):
                    data = z.read(item)
                    member["sha256"] = hashlib.sha256(data).hexdigest()
                    parsed = json.loads(data)
                    member["markup_summary"] = [{"type": m.get("type"), "coordinateSystem": m.get("coordinateSystem"),
                        "n_points": len(m.get("controlPoints", [])),
                        "label_examples": [x.get("label") for x in m.get("controlPoints", [])[:5]]}
                        for m in parsed.get("markups", [])]
                row["members"].append(member)
    return row

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    folders = [ROOT / "Fudan82_usable", ROOT / "Data0713_116/label_data4train", ROOT / "Data0713_116/label_data4tst"]
    names = [{x.stem for x in f.glob("*.mrb")} for f in folders]
    overlap = {"fudan_vs_train_same_basename": sorted(names[0] & names[1]),
               "fudan_vs_test_same_basename": sorted(names[0] & names[2]),
               "train_vs_test_same_basename": sorted(names[1] & names[2]),
               "warning": "Basename overlap is a duplicate candidate, not a patient-identity conclusion."}
    rows = [inspect(next(iter(sorted(f.glob("*.mrb"))))) for f in folders]
    (OUT / "bundle_headers.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "duplicate_candidates.json").write_text(json.dumps(overlap, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Duplicate basename counts:", {k: len(v) for k, v in overlap.items() if isinstance(v, list)})
    for row in rows:
        print(row["path"], "selected members:", len(row["members"]))
        for m in row["members"]:
            print(m["name"], m["bytes"], m.get("markup_summary", []))
            if "header" in m:
                print(" | ".join(m["header"][:12]))

if __name__ == "__main__":
    main()

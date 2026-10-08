"""Run inside Slicer with --no-main-window --python-script; read-only probe."""
from pathlib import Path
import json
import sys
import traceback
import slicer
import vtk

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/WO-016/probe"

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"version": slicer.app.applicationVersion, "revision": slicer.app.repositoryRevision,
              "mode": "read-only no-main-window", "status": "failed"}
    try:
        scene = ROOT / "Fudan82_usable/7001_TOF.mrb"
        loaded = slicer.util.loadScene(str(scene))
        report["scene"] = scene.relative_to(ROOT).as_posix()
        report["loaded"] = bool(loaded)
        if not loaded:
            raise RuntimeError("MRB scene load returned false")
        volumes = []
        for node in slicer.util.getNodesByClass("vtkMRMLScalarVolumeNode"):
            matrix = vtk.vtkMatrix4x4()
            node.GetIJKToRASMatrix(matrix)
            volumes.append({"name": node.GetName(), "dimensions": list(node.GetImageData().GetDimensions()) if node.GetImageData() else None,
                            "ijk_to_ras": [[matrix.GetElement(i, j) for j in range(4)] for i in range(4)],
                            "parent_transform": node.GetTransformNodeID()})
        report["volumes"] = volumes
        report["markups"] = [{"name": n.GetName(), "points": n.GetNumberOfControlPoints(), "parent_transform": n.GetTransformNodeID()}
                             for n in slicer.util.getNodesByClass("vtkMRMLMarkupsNode")]
        report["segmentations"] = [{"name": n.GetName(), "n_segments": n.GetSegmentation().GetNumberOfSegments(), "parent_transform": n.GetTransformNodeID()}
                                   for n in slicer.util.getNodesByClass("vtkMRMLSegmentationNode")]
        report["status"] = "passed"
        report["limitations"] = "Software/scene parsing and coordinates only; no expert anatomy review or clinical accuracy measurement"
    except Exception:
        report["error"] = traceback.format_exc()
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    slicer.util.exit(0 if report["status"] == "passed" else 1)

main()

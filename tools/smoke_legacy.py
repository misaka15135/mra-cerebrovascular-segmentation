"""Execute unchanged legacy M2/M3/M4 on a synthetic branched tube, not clinical evaluation."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import nibabel as nib
import numpy as np
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "previous/第9组_专综材料"
OUT = ROOT / "artifacts/WO-001/smoke"

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    mask = np.zeros((64, 64, 64), dtype=bool)
    mask[32, 32, 8:34] = True
    for k in range(24):
        mask[32-k, 32, 32+k] = True
        mask[32+k, 32, 32+k] = True
    mask = binary_dilation(mask, iterations=2)
    affine = np.diag([-0.3, -0.5, 0.7, 1.0])
    affine[:3, 3] = [10, 20, -30]
    mask_path = OUT / "synthetic_mask.nii.gz"
    nib.save(nib.Nifti1Image(mask.astype(np.uint8), affine), mask_path)
    m2, m3, m4 = [OUT / n for n in ["m2", "m3", "m4"]]
    checkpoint = next(LEGACY.glob("artifacts/**/gnn_model_best.pt"))
    cmds = [
        [sys.executable, str(LEGACY / "scripts/core/graph_builder.py"), "--input_file", str(mask_path), "--output_dir", str(m2)],
        [sys.executable, str(LEGACY / "scripts/gnn/infer_gnn.py"), "--nodes_csv", str(m2 / "synthetic_mask_nodes.csv"),
         "--edges_csv", str(m2 / "synthetic_mask_edges.csv"), "--model_ckpt", str(checkpoint), "--output_dir", str(m3),
         "--structured_decode", "gated_pooling_side", "--class_table", str(LEGACY / "data/fudan/lists/fudan_class_id_table.json")],
        [sys.executable, str(LEGACY / "scripts/core/propagate_labels.py"), "--mask_nii", str(mask_path),
         "--nodes_labeled_csv", str(m3 / "synthetic_mask_nodes_labeled.csv"), "--edges_csv", str(m2 / "synthetic_mask_edges.csv"), "--output_dir", str(m4)]
    ]
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    steps = []
    for i, cmd in enumerate(cmds, 2):
        t = time.perf_counter()
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=240)
        (OUT / f"m{i}.log").write_text(result.stdout + "\n" + result.stderr, encoding="utf-8")
        steps.append({"module": i, "command": cmd, "returncode": result.returncode, "seconds": time.perf_counter()-t})
        if result.returncode:
            (OUT / "report.json").write_text(json.dumps({"status": "failed", "steps": steps}, ensure_ascii=False, indent=2), encoding="utf-8")
            print(result.stdout + result.stderr)
            return 1
    labels = list(m4.glob("*_multiclass.nii.gz"))
    if len(labels) != 1:
        raise RuntimeError(f"Expected one multiclass output, found {labels}")
    image = nib.load(labels[0])
    values = np.asarray(image.dataobj)
    assert values.shape == mask.shape
    assert np.allclose(image.affine, affine)
    assert np.count_nonzero(values[~mask]) == 0
    assert np.count_nonzero(values[mask]) > 0
    report = {"status": "passed", "scope": "synthetic legacy M2/M3/M4 interface check only", "clinical_accuracy": None,
              "steps": steps, "shape_affine_and_no_outside_mask": "passed", "unique_labels": np.unique(values).tolist()}
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())

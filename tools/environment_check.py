"""Verify versions, CUDA execution, PyG and local checkpoint architecture metadata."""
from pathlib import Path
import importlib
import importlib.metadata as metadata
import json
import platform
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts/WO-001/environment"

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"python": sys.version, "executable": sys.executable, "platform": platform.platform(), "imports": {}, "errors": []}
    packages = {"yaml": "PyYAML", "numpy": "numpy", "pandas": "pandas", "scipy": "scipy", "skimage": "scikit-image",
                "sklearn": "scikit-learn", "skan": "skan", "networkx": "networkx", "nibabel": "nibabel", "SimpleITK": "SimpleITK",
                "nrrd": "pynrrd", "pyvista": "pyvista", "torch": "torch", "torch_geometric": "torch-geometric", "nnunetv2": "nnunetv2"}
    for name, dist in packages.items():
        try:
            importlib.import_module(name)
            report["imports"][name] = metadata.version(dist)
        except Exception:
            report["errors"].append({"module": name, "error": traceback.format_exc()})
    try:
        import torch
        from torch_geometric.nn import SAGEConv
        report["cuda"] = {"available": torch.cuda.is_available(), "runtime": torch.version.cuda}
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable on this NVIDIA machine")
        report["cuda"]["device"] = torch.cuda.get_device_name(0)
        a = torch.arange(16, dtype=torch.float32, device="cuda").reshape(4, 4)
        assert torch.isfinite(a @ a.T).all()
        conv = SAGEConv(8, 4).cuda()
        result = conv(torch.ones(4, 8, device="cuda"), torch.tensor([[0, 1, 2], [1, 2, 3]], device="cuda"))
        assert tuple(result.shape) == (4, 4)
        report["cuda"]["tensor_and_sage_forward"] = "passed"
        legacy = ROOT / "previous/第9组_专综材料"
        gnn = next(legacy.glob("artifacts/**/gnn_model_best.pt"))
        ckpt = torch.load(gnn, map_location="cpu", weights_only=False)
        report["gnn_checkpoint"] = {"path": gnn.relative_to(ROOT).as_posix(), "keys": sorted(ckpt),
            "model_type": ckpt.get("model_type"), "in_channels": ckpt.get("in_channels"),
            "n_classes": len(ckpt.get("index_to_label", {})), "feature_schema": ckpt.get("feature_schema")}
        seg = next(legacy.glob("data/**/checkpoint_best.pth"))
        ckpt = torch.load(seg, map_location="cpu", weights_only=False)
        report["segmentation_checkpoint"] = {"path": seg.relative_to(ROOT).as_posix(), "keys": sorted(ckpt),
            "trainer_name": ckpt.get("trainer_name"), "current_epoch": ckpt.get("current_epoch"),
            "inference_allowed_mirroring_axes": ckpt.get("inference_allowed_mirroring_axes")}
        from nnunetv2.utilities.find_class_by_name import recursive_find_python_class
        import nnunetv2
        trainer = recursive_find_python_class(str(Path(nnunetv2.__path__[0]) / "training/nnUNetTrainer"),
                                             ckpt.get("trainer_name", "nnUNetTrainer_Vessel"), "nnunetv2.training.nnUNetTrainer")
        report["custom_trainer_available"] = trainer is not None
        report["full_m1_status"] = "trainer_found_but_not_inferred" if trainer else "blocked_missing_original_custom_trainer"
    except Exception:
        report["errors"].append({"module": "cuda_or_checkpoint", "error": traceback.format_exc()})
    report["nvidia_smi"] = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv"],
                                         capture_output=True, text=True).stdout.strip()
    report["status"] = "passed" if not report["errors"] else "failed"
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1

if __name__ == "__main__":
    sys.exit(main())

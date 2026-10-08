from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Single-case nnUNetv2 segmentation from a trained model folder.")
    p.add_argument("--input_mra", required=True, help="Input single-case MRA NIfTI, usually <case>_0000.nii.gz")
    p.add_argument("--output_mask", required=True, help="Final binary mask output path")
    p.add_argument(
        "--model_checkpoint",
        required=True,
        help="nnUNet model folder, e.g. .../Dataset116_xxx/nnUNetTrainer_Vessel__nnUNetPlans__3d_fullres",
    )
    p.add_argument("--fold", default="0", help="Fold id passed to nnUNetv2_predict")
    p.add_argument("--checkpoint_name", default="checkpoint_best.pth", help="Checkpoint name")
    p.add_argument(
        "--nnunet_predict_bin",
        default=os.environ.get("NNUNET_PREDICT_BIN", "nnUNetv2_predict"),
        help="Path to nnUNetv2_predict binary (or set NNUNET_PREDICT_BIN)",
    )
    p.add_argument(
        "--nnunet_raw",
        default="",
        help="Optional nnUNet_raw override. If omitted, inferred from model folder sibling layout when possible.",
    )
    p.add_argument(
        "--nnunet_preprocessed",
        default="",
        help="Optional nnUNet_preprocessed override. If omitted, inferred from model folder sibling layout when possible.",
    )
    p.add_argument(
        "--nnunet_results",
        default="",
        help="Optional nnUNet_results override. If omitted, inferred from model folder sibling layout when possible.",
    )
    return p


def parse_model_folder(model_folder: Path) -> tuple[str, str, str, str]:
    dataset_dir = model_folder.parent.name
    model_dir = model_folder.name

    m = re.match(r"Dataset(\d+)_", dataset_dir)
    if not m:
        raise ValueError(f"Cannot parse dataset id from parent folder: {dataset_dir}")
    dataset_id = m.group(1)

    parts = model_dir.split("__")
    if len(parts) != 3:
        raise ValueError(f"Expected trainer__plans__config folder, got: {model_dir}")
    trainer, plans, config = parts
    return dataset_id, trainer, plans, config


def infer_nnunet_roots(model_folder: Path, args: argparse.Namespace) -> tuple[str, str, str]:
    if args.nnunet_raw and args.nnunet_preprocessed and args.nnunet_results:
        return args.nnunet_raw, args.nnunet_preprocessed, args.nnunet_results

    results_root = Path(args.nnunet_results) if args.nnunet_results else model_folder.parents[1]
    nnunet_data_root = results_root.parent
    raw_root = Path(args.nnunet_raw) if args.nnunet_raw else nnunet_data_root / "nnUNet_raw"
    pre_root = Path(args.nnunet_preprocessed) if args.nnunet_preprocessed else nnunet_data_root / "nnUNet_preprocessed"
    return str(raw_root), str(pre_root), str(results_root)


def infer_case_id(input_mra: Path, output_mask: Path) -> str:
    name = input_mra.name
    if name.endswith("_0000.nii.gz"):
        return name[: -len("_0000.nii.gz")]
    if output_mask.name.endswith("_mask.nii.gz"):
        return output_mask.name[: -len("_mask.nii.gz")]
    if output_mask.suffix == ".gz" and output_mask.name.endswith(".nii.gz"):
        return output_mask.name[: -len(".nii.gz")]
    return input_mra.stem


def main() -> None:
    args = build_parser().parse_args()
    input_mra = Path(args.input_mra).resolve()
    output_mask = Path(args.output_mask).resolve()
    model_folder = Path(args.model_checkpoint).resolve()
    predict_bin_raw = args.nnunet_predict_bin
    predict_bin = Path(shutil.which(predict_bin_raw) or predict_bin_raw)
    if not predict_bin.is_file():
        raise FileNotFoundError(
            f"nnUNetv2_predict not found: {predict_bin_raw}. "
            "Install nnunetv2 or set NNUNET_PREDICT_BIN."
        )
    predict_bin = predict_bin.resolve()

    if not input_mra.is_file():
        raise FileNotFoundError(f"input MRA not found: {input_mra}")
    if not model_folder.is_dir():
        raise FileNotFoundError(f"model folder not found: {model_folder}")

    dataset_id, trainer, plans, config = parse_model_folder(model_folder)
    nnunet_raw, nnunet_preprocessed, nnunet_results = infer_nnunet_roots(model_folder, args)
    case_id = infer_case_id(input_mra, output_mask)
    output_mask.parent.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["nnUNet_raw"] = nnunet_raw
    env["nnUNet_preprocessed"] = nnunet_preprocessed
    env["nnUNet_results"] = nnunet_results

    with tempfile.TemporaryDirectory(prefix=f"nnunet_in_{case_id}_") as in_dir_str, tempfile.TemporaryDirectory(
        prefix=f"nnunet_out_{case_id}_"
    ) as out_dir_str:
        in_dir = Path(in_dir_str)
        out_dir = Path(out_dir_str)
        input_link = in_dir / f"{case_id}_0000.nii.gz"
        pred_file = out_dir / f"{case_id}.nii.gz"

        try:
            input_link.symlink_to(input_mra)
        except OSError:
            shutil.copy2(input_mra, input_link)

        cmd = [
            str(predict_bin),
            "-i",
            str(in_dir),
            "-o",
            str(out_dir),
            "-d",
            dataset_id,
            "-p",
            plans,
            "-tr",
            trainer,
            "-c",
            config,
            "-f",
            str(args.fold),
            "-chk",
            args.checkpoint_name,
            "--disable_tta",
        ]
        subprocess.run(cmd, check=True, env=env)

        if not pred_file.is_file():
            raise FileNotFoundError(f"nnUNet output missing: {pred_file}")
        shutil.copy2(pred_file, output_mask)


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import nibabel as nib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.common.utils import ensure_dir, require_file, setup_logger


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Module 0 physical pre-enhancement wrapper")
    p.add_argument("--input_mra", required=True, help="Single input MRA NIfTI")
    p.add_argument("--output_dir", required=True, help="Output directory for enhanced MRA")
    p.add_argument("--case_id", required=True, help="Case id")
    p.add_argument("--output_mra_name", default="{case_id}.nii.gz", help="Output file name template")
    p.add_argument("--clip_percentile", type=float, default=99.5, help="Upper percentile for clipping")
    p.add_argument(
        "--background_percentile",
        type=float,
        default=0.0,
        help="Legacy option for background zeroing. Disabled by default.",
    )
    p.add_argument(
        "--enable_background_zero",
        action="store_true",
        help="Enable background percentile zeroing (disabled by default).",
    )
    # Legacy Frangi params are kept for CLI compatibility, but disabled by default.
    p.add_argument("--frangi_sigma_start", type=float, default=1.0)
    p.add_argument("--frangi_sigma_end", type=float, default=4.0, help="exclusive upper bound")
    p.add_argument("--frangi_sigma_step", type=float, default=1.0)
    p.add_argument("--alpha", type=float, default=0.5, help="Legacy blend weight (unused when Frangi disabled)")
    p.add_argument(
        "--enable_frangi",
        action="store_true",
        help="Enable legacy Frangi branch (disabled by default; not recommended).",
    )
    return p


def process_case(args: argparse.Namespace) -> Path:
    logger = setup_logger("module0")
    input_mra = require_file(args.input_mra, "input mra")
    output_dir = ensure_dir(args.output_dir)
    output_path = output_dir / args.output_mra_name.format(case_id=args.case_id)

    img = nib.load(str(input_mra))
    data = img.get_fdata(dtype=np.float32)

    clip_value = float(np.percentile(data, args.clip_percentile))
    data_clipped = np.clip(data, a_min=0.0, a_max=clip_value)

    # Default policy: clipping-only. Avoid background zeroing and Frangi to reduce artifacts.
    if args.enable_background_zero and args.background_percentile > 0:
        bg_threshold = float(np.percentile(data_clipped, args.background_percentile))
        data_clipped[data_clipped < bg_threshold] = 0.0
        logger.info("Background zeroing enabled at percentile=%.3f", args.background_percentile)

    if args.enable_frangi:
        logger.warning("Legacy Frangi branch requested, but clipping-only mode is recommended.")

    out_img = nib.Nifti1Image(data_clipped.astype(np.float32), img.affine, img.header)
    nib.save(out_img, str(output_path))
    logger.info("Module0 done: %s -> %s", input_mra, output_path)
    return output_path


def main() -> None:
    args = build_parser().parse_args()
    process_case(args)


if __name__ == "__main__":
    main()

from __future__ import annotations

import argparse
from pathlib import Path

import nibabel as nib
import numpy as np


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Simple threshold segmentation for E2E pipeline smoke test.")
    p.add_argument("--input_mra", required=True, type=Path)
    p.add_argument("--output_mask", required=True, type=Path)
    p.add_argument("--model_checkpoint", default="")
    p.add_argument("--percentile", type=float, default=92.0)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    img = nib.load(str(args.input_mra))
    data = img.get_fdata(dtype=np.float32)
    thr = float(np.percentile(data, args.percentile))
    mask = (data >= thr).astype(np.uint8)
    out = nib.Nifti1Image(mask, img.affine, img.header)
    args.output_mask.parent.mkdir(parents=True, exist_ok=True)
    nib.save(out, str(args.output_mask))


if __name__ == "__main__":
    main()

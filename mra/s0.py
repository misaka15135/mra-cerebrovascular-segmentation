"""Freeze a source grid, resample TOF and ingest a fixed estimator's vessel probabilities."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import nibabel as nib
import numpy as np
from nibabel.affines import apply_affine
from scipy.ndimage import affine_transform

from .common import (
    array_hash,
    check_grid,
    corners,
    digest,
    file_hash,
    grid,
    read_json,
    save_nii,
    write_json,
)


def prepare(source, root, *, spacing=None, crop=None, center_size=None):
    """crop = [start_ijk, stop_ijk) on the uncropped, axis-aligned RAS grid."""
    source, out = Path(source), Path(root) / "s0"
    if out.exists():
        raise FileExistsError("use a new case directory for each S0 preparation")
    if not source.name.lower().endswith((".nii", ".nii.gz")):
        raise ValueError("expected .nii or .nii.gz")
    img = nib.load(source)
    if len(img.shape) != 3 or not np.isfinite(img.affine).all():
        raise ValueError("expected a finite 3-D TOF NIfTI")
    unit = img.header.get_xyzt_units()[0]
    if unit not in ("mm", "unknown"):
        raise ValueError("expected millimetres")
    native = grid(img)
    if spacing is None:
        permutation = np.argsort(nib.orientations.io_orientation(img.affine)[:, 0])
        spacing = nib.affines.voxel_sizes(img.affine)[permutation]
    step = np.asarray(spacing, dtype=float)
    if step.shape != (3,) or not np.isfinite(step).all() or (step <= 0).any():
        raise ValueError("spacing must be three positive millimetre values")
    pts = apply_affine(img.affine, corners([0] * 3, np.array(img.shape) - 1))
    full = np.ceil(np.ptp(pts, axis=0) / step - 1e-7).astype(int) + 1
    if center_size is not None:
        size = np.asarray(center_size)
        if crop is not None or size.shape != (3,) or size.dtype.kind not in "iu" or (size <= 0).any():
            raise ValueError("use either a positive centre window size or crop bounds")
        size = np.minimum(size, full)
        start = (full - size) // 2
        crop = [start, start + size]
    bounds = np.array([[0, 0, 0], full] if crop is None else crop)
    if (
        bounds.shape != (2, 3)
        or bounds.dtype.kind not in "iu"
        or (bounds[0] < 0).any()
        or (bounds[1] > full).any()
        or (bounds[1] <= bounds[0]).any()
    ):
        raise ValueError(f"crop must be inside {full.tolist()} and nonempty")
    aff = np.diag([*step, 1.0])
    aff[:3, 3] = pts.min(0) + step * bounds[0]
    # Match NIfTI-1 sform precision before doing any interpolation.
    aff = aff.astype(np.float32).astype(float)
    shape = tuple(bounds[1] - bounds[0])
    transform = np.linalg.inv(img.affine) @ aff
    # Read the source extent needed for trilinear interpolation, including a one-voxel halo.
    samples = apply_affine(transform, corners([0] * 3, np.array(shape) - 1))
    low = np.maximum(0, np.floor(samples.min(0)).astype(int) - 1)
    high = np.minimum(img.shape, np.ceil(samples.max(0)).astype(int) + 2)
    if (low >= high).any():
        raise ValueError("crop does not intersect the source")
    region = tuple(slice(int(i), int(j)) for i, j in zip(low, high))
    raw = np.asarray(img.dataobj[region], dtype=np.float32)
    if not np.isfinite(raw).all():
        raise ValueError("non-finite TOF")
    local = transform.copy()
    local[:3, 3] -= low
    aligned = affine_transform(raw, local, output_shape=shape, order=1, mode="grid-constant")
    out.mkdir(parents=True, exist_ok=False)
    original = "original.nii.gz" if source.name.lower().endswith(".nii.gz") else "original.nii"
    shutil.copyfile(source, out / original)
    save_nii(out / "aligned.nii.gz", aligned, aff)
    model = grid(nib.load(out / "aligned.nii.gz"))
    space = dict(
        original=original,
        original_hash=file_hash(out / original),
        native=native,
        native_unit=unit,
        model=model,
        uncropped_shape=full.tolist(),
        crop_ijk=bounds.tolist(),
        native_to_model=np.linalg.inv(transform).tolist(),
        model_to_native=transform.tolist(),
        aligned_hash=array_hash(aligned),
    )
    space["grid_id"] = digest(space)
    write_json(out / "space.json", space)
    return space


def demo_probability(volume):
    """Simulation on bright synthetic tubes. No learned weights or calibration."""
    low, high = np.percentile(volume, [50, 99.95])
    if high <= low:
        high = volume.max()
    if high <= low:
        return np.zeros_like(volume)
    return np.clip((volume - np.float32(low)) / np.float32(high - low), 0, 1)


def nnunet(
    aligned,
    folder,
    *,
    fold="0",
    checkpoint="checkpoint_best.pth",
    executable="nnUNetv2_predict_from_modelfolder",
):
    """Adapter for the archived binary dataset's SimpleITKIO layout only."""
    folder = Path(folder).resolve()
    dataset = read_json(folder / "dataset.json")
    plans = read_json(folder / "plans.json")
    if plans["image_reader_writer"] != "SimpleITKIO" or dataset["labels"] != {"background": 0, "vessel": 1}:
        raise ValueError("expected SimpleITKIO and binary vessel class 1")
    if not (folder / f"fold_{fold}" / checkpoint).is_file():
        raise FileNotFoundError("missing trained nnU-Net checkpoint")
    with tempfile.TemporaryDirectory() as tmp:
        inp, out = Path(tmp) / "input", Path(tmp) / "output"
        inp.mkdir()
        out.mkdir()
        shutil.copyfile(aligned, inp / "case_0000.nii.gz")
        subprocess.run(
            [
                executable,
                "-i",
                str(inp),
                "-o",
                str(out),
                "-m",
                str(folder),
                "-f",
                str(fold),
                "-chk",
                checkpoint,
                "--save_probabilities",
            ],
            check=True,
        )
        ref = grid(nib.load(aligned))
        check_grid(nib.load(out / "case.nii.gz"), ref)
        with np.load(out / "case.npz", allow_pickle=False) as data:
            prob = data["probabilities"]
            if prob.shape != (2, *reversed(ref["shape"])):
                raise ValueError("expected two probability channels in C,Z,Y,X order")
            return prob[1].transpose(2, 1, 0)


def segment(root, *, tau=0.5, probability=None, model_folder=None, demo=False, **options):
    out = Path(root) / "s0"
    if (out / "initial.json").exists():
        raise FileExistsError("S0 already frozen")
    if not 0 < tau <= 1 or sum([probability is not None, model_folder is not None, demo]) != 1:
        raise ValueError("select one probability source and 0 < tau <= 1")
    space = read_json(out / "space.json")
    if space["grid_id"] != digest({k: v for k, v in space.items() if k != "grid_id"}):
        raise ValueError("S0 space record changed")
    aligned = out / "aligned.nii.gz"
    image = nib.load(aligned)
    check_grid(image, space["model"])
    volume = image.get_fdata(dtype=np.float32)
    if array_hash(volume) != space["aligned_hash"]:
        raise ValueError("aligned TOF changed")
    if demo:
        p, backend = demo_probability(volume), "intensity-demo"
    elif probability is not None:
        prediction = nib.load(probability)
        check_grid(prediction, space["model"])
        p, backend = prediction.get_fdata(dtype=np.float32), "supplied"
    else:
        p = nnunet(aligned, model_folder, **options)
        backend = dict(name=Path(model_folder).name, **options)
    p = np.asarray(p, dtype=np.float32)
    if p.shape != image.shape or not np.isfinite(p).all() or p.min() < 0 or p.max() > 1:
        raise ValueError("P0 must contain finite probabilities in [0,1] on the model grid")
    mask = (p >= tau).astype(np.uint8)
    save_nii(out / "P0.nii.gz", p, image.affine)
    save_nii(out / "B0.nii.gz", mask, image.affine)
    record = dict(
        space_hash=digest(space),
        backend=backend,
        demo=demo,
        tau=tau,
        probability_hash=array_hash(p),
        mask_hash=array_hash(mask),
        mask_version="B0",
    )
    write_json(out / "initial.json", record)
    return record

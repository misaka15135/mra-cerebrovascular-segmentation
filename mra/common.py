"""Small file and geometry primitives shared by the three stages."""

from __future__ import annotations

import hashlib
import json
from itertools import product
from pathlib import Path

import nibabel as nib
import numpy as np
from nibabel.affines import apply_affine


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_fields)


def write_json(path, obj):
    body = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(body + "\n")


def canonical_bytes(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def digest(obj):
    return hashlib.sha256(canonical_bytes(obj)).hexdigest()


def array_hash(arr):
    h = hashlib.sha256(str((arr.shape, arr.dtype.str)).encode())
    # NIfTI volumes are often Fortran ordered. Preserve the existing C-order digest
    # without allocating a second full-size volume for a transpose or ROI view.
    if arr.flags.c_contiguous or arr.nbytes <= 256 * 1024:
        h.update(np.ascontiguousarray(arr).view(np.uint8))
    else:
        with np.nditer(
            arr,
            order="C",
            flags=["external_loop", "buffered"],
            op_flags=["readonly", "contig"],
            buffersize=65536,
        ) as chunks:
            for chunk in chunks:
                h.update(chunk.view(np.uint8))
    return h.hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    block = memoryview(bytearray(128 * 1024))
    with Path(path).open("rb") as f:
        while count := f.readinto(block):
            h.update(block[:count])
    return h.hexdigest()


def grid(image):
    return dict(
        shape=list(image.shape),
        ijk_to_ras=image.affine.tolist(),
        ras_to_ijk=np.linalg.inv(image.affine).tolist(),
        spacing_mm=nib.affines.voxel_sizes(image.affine).tolist(),
        axes=list(nib.aff2axcodes(image.affine)),
    )


def check_grid(image, ref):
    if (
        list(image.shape) != ref["shape"]
        or not np.allclose(image.affine, ref["ijk_to_ras"], rtol=0, atol=1e-5)
        or image.header.get_xyzt_units()[0] not in ("mm", "unknown")
    ):
        raise ValueError("NIfTI grid mismatch (shape, affine or units)")


def save_nii(path, data, affine):
    img = nib.Nifti1Image(data, affine)
    img.header.set_xyzt_units("mm")
    nib.save(img, path)


def binary(arr, shape):
    arr = np.asarray(arr)
    if arr.shape != tuple(shape) or not ((arr == 0) | (arr == 1)).all():
        raise ValueError("expected binary mask on the model grid")
    return arr.astype(np.uint8, copy=False)


def ijk(points, shape):
    pts = np.asarray(points)
    if pts.shape == (0,):
        return np.empty((0, 3), dtype=int)
    if (
        pts.ndim != 2
        or pts.shape[1] != 3
        or pts.dtype.kind not in "iu"
        or (pts < 0).any()
        or (pts >= shape).any()
    ):
        raise ValueError("expected in-bounds integer IJK triplets")
    return pts.astype(np.intp, copy=False)


def corners(low, high):
    return np.array(list(product(*zip(low, high))))


def box_ras(model, start, stop):
    """Convert a half-open index box into inclusive RAS voxel-centre bounds."""
    pts = apply_affine(model["ijk_to_ras"], corners(start, np.array(stop) - 1))
    return [pts.min(0).tolist(), pts.max(0).tolist()]


def box_slices(model, roi):
    """S0 model axes are R,A,S. Clip at the image boundary, never enlarge the ROI."""
    ras = np.asarray(roi, dtype=float)
    if ras.shape != (2, 3) or not np.isfinite(ras).all() or (ras[0] > ras[1]).any():
        raise ValueError("invalid RAS ROI bounds")
    lo, hi = apply_affine(model["ras_to_ijk"], ras)
    start = np.maximum(0, np.ceil(lo - 1e-6)).astype(int)
    stop = np.minimum(model["shape"], np.floor(hi + 1e-6) + 1).astype(int)
    if (start >= stop).any():
        raise ValueError("RAS ROI contains no voxel centre")
    return tuple(slice(int(a), int(b)) for a, b in zip(start, stop))


def metadata(root):
    space = read_json(Path(root) / "s0/space.json")
    info = read_json(Path(root) / "s0/initial.json")
    if info["space_hash"] != digest(space):
        raise ValueError("S0 space record changed")
    return space, info


def load_volume(root, name, model, expected):
    img = nib.load(Path(root) / f"s0/{name}.nii.gz")
    check_grid(img, model)
    arr = img.get_fdata(dtype=np.float32)
    if array_hash(arr) != expected:
        raise ValueError(f"frozen {name} changed")
    return arr

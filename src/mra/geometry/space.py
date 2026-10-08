"""Explicit affine geometry in millimetres, with RAS as the world convention.

NRRD per-axis direction vectors form COLUMNS of IJK-to-world, not rows.
Parent transforms supplied here must already be matrices in Slicer RAS.
"""
from dataclasses import dataclass
import numpy as np

LPS_TO_RAS = np.diag([-1., -1., 1., 1.])


def coordinate_basis(name):
    mapping = {"RAS": np.eye(4), "right-anterior-superior": np.eye(4),
               "LPS": LPS_TO_RAS, "left-posterior-superior": LPS_TO_RAS}
    if name not in mapping:
        raise ValueError(f"Unknown coordinate convention: {name!r}")
    return mapping[name].copy()


def checked_affine(matrix):
    matrix = np.asarray(matrix, dtype=np.float64)
    if (matrix.shape != (4, 4) or not np.isfinite(matrix).all()
            or not np.allclose(matrix[3], [0, 0, 0, 1], atol=1e-12, rtol=0)
            or abs(np.linalg.det(matrix[:3, :3])) < 1e-12):
        raise ValueError("Expected a finite, invertible affine 4x4 matrix")
    return matrix.copy()


def apply_affine(matrix, points):
    matrix = checked_affine(matrix)
    points = np.asarray(points, dtype=np.float64)
    if points.ndim < 1 or points.shape[-1] != 3 or not np.isfinite(points).all():
        raise ValueError("Points must have final dimension 3 and finite coordinates")
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def points_to_ras(points, source_convention, parent_to_world=None):
    parent = np.eye(4) if parent_to_world is None else checked_affine(parent_to_world)
    return apply_affine(parent @ coordinate_basis(source_convention), points)


@dataclass(frozen=True)
class Grid:
    shape: tuple
    affine_ras: np.ndarray

    def __post_init__(self):
        if len(self.shape) != 3 or any(not isinstance(n, (int, np.integer)) or n <= 0 for n in self.shape):
            raise ValueError("Grid needs three positive sizes")
        affine = checked_affine(self.affine_ras)
        affine.flags.writeable = False
        object.__setattr__(self, "shape", tuple(int(n) for n in self.shape))
        object.__setattr__(self, "affine_ras", affine)

    def to_world(self, ijk):
        return apply_affine(self.affine_ras, ijk)

    def to_ijk(self, world_ras):
        return apply_affine(np.linalg.inv(self.affine_ras), world_ras)

    def as_dict(self):
        return {"shape": list(self.shape), "ijk_to_world_ras_mm": self.affine_ras.tolist()}


def grid_from_nrrd(header, parent_to_world=None, assume_slicer_mm=False):
    sizes = np.asarray(header["sizes"], dtype=int)
    directions = np.asarray(header["space directions"], dtype=float)
    if directions.shape != (len(sizes), 3):
        raise ValueError("Unsupported NRRD directions layout")
    spatial = np.isfinite(directions).all(axis=1)
    if int(spatial.sum()) != 3 or any(sizes[~spatial] != 1):
        raise ValueError("Only 3D or singleton nonspatial axes supported; never collapse multilayer labels")
    units = header.get("space units")
    if units is None and not assume_slicer_mm:
        raise ValueError("Missing physical units; caller must explicitly authorize Slicer mm convention")
    if units is not None and any(str(u) not in {"mm", "millimeter", "millimetre"} for u in units):
        raise ValueError(f"Unsupported physical units: {units}")
    native = np.eye(4)
    native[:3, :3] = directions[spatial].T
    native[:3, 3] = header["space origin"]
    parent = np.eye(4) if parent_to_world is None else checked_affine(parent_to_world)
    return Grid(tuple(sizes[spatial]), parent @ coordinate_basis(header["space"]) @ native)


def grid_from_nifti(image, parent_to_world=None):
    if len(image.shape) != 3:
        raise ValueError("Only 3D NIfTI images supported")
    if image.header.get_xyzt_units()[0] != "mm":
        raise ValueError("NIfTI spatial units must explicitly be mm")
    if not int(image.header["sform_code"]) and not int(image.header["qform_code"]):
        raise ValueError("NIfTI lacks a coded spatial affine")
    parent = np.eye(4) if parent_to_world is None else checked_affine(parent_to_world)
    return Grid(tuple(image.shape), parent @ checked_affine(image.affine))


def integer_crop_offset(source, target, tolerance=1e-6):
    mapping = np.linalg.inv(target.affine_ras) @ source.affine_ras
    offset = np.rint(mapping[:3, 3]).astype(int)
    if (np.allclose(mapping[:3, :3], np.eye(3), atol=tolerance, rtol=0)
            and np.allclose(mapping[:3, 3], offset, atol=tolerance, rtol=0)):
        return offset
    return None


def align_labels_to_grid(labels, source, target):
    """Categorical nearest-neighbour alignment; cropped grids copied exactly."""
    if labels.shape != source.shape or labels.dtype.kind not in "biu":
        raise ValueError("Labels must be boolean/integer and match source shape")
    offset = integer_crop_offset(source, target)
    if offset is not None:
        out = np.zeros(target.shape, dtype=labels.dtype)
        start = np.maximum(offset, 0)
        stop = np.minimum(offset + source.shape, target.shape)
        if np.all(stop > start):
            dst = tuple(slice(int(a), int(b)) for a, b in zip(start, stop))
            src = tuple(slice(int(a), int(b)) for a, b in zip(start-offset, stop-offset))
            out[dst] = labels[src]
        return out
    from scipy.ndimage import affine_transform
    mapping = np.linalg.inv(source.affine_ras) @ target.affine_ras
    return affine_transform(labels, mapping[:3, :3], offset=mapping[:3, 3],
                            output_shape=target.shape, order=0, mode="constant", cval=0, prefilter=False)


def sample_nearest(volume, grid, world_ras):
    if volume.shape != grid.shape:
        raise ValueError("Volume shape and grid differ")
    ijk = grid.to_ijk(world_ras)
    indices = np.floor(ijk + .5).astype(np.int64)
    valid = ((indices >= 0) & (indices < np.array(grid.shape))).all(axis=-1)
    values = np.zeros(valid.shape, dtype=volume.dtype)
    values[valid] = volume[tuple(indices[valid].T)]
    return values, valid

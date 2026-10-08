#!/usr/bin/env python3
"""
遍历 Fudan MRB 解压目录，检查 volumeInMni.nrrd / Segmentation.seg.nrrd 等是否存在且可读。
可选：安装 SimpleITK 后对 volume 做快速体素级检查。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


def find_one(root: Path, name: str) -> Path | None:
    hits = list(root.rglob(name))
    return hits[0] if hits else None


# 院内导出命名不一致：部分病例为 Segmentation.seg.nrrd，训练集常见为 TOFSeg.seg.nrrd（Slicer segmentation）
_VESSEL_SEG_CANDIDATES = ("Segmentation.seg.nrrd", "TOFSeg.seg.nrrd")


def find_vessel_segmentation(root: Path) -> tuple[Path | None, str]:
    for name in _VESSEL_SEG_CANDIDATES:
        p = find_one(root, name)
        if p is not None:
            return p, name
    return None, ""


def try_sitk_volume(path: Path) -> dict | None:
    try:
        import SimpleITK as sitk
    except ImportError:
        return None
    img = sitk.ReadImage(str(path), sitk.sitkFloat32)
    arr = sitk.GetArrayFromImage(img)
    return {
        "size_xyz": list(img.GetSize()),
        "spacing": [round(x, 6) for x in img.GetSpacing()],
        "origin": [round(x, 4) for x in img.GetOrigin()],
        "dtype": arr.dtype.name,
        "min": float(arr.min()),
        "max": float(arr.max()),
        "mean": float(arr.mean()),
        "nonzero_frac": float((arr != 0).mean()),
    }


def scan_case(case_root: Path, sitk_check: bool) -> dict:
    root = case_root.resolve()
    vol = find_one(root, "volumeInMni.nrrd")
    itof = find_one(root, "interpTOF.nrrd")
    seg, seg_name = find_vessel_segmentation(root)
    h5 = find_one(root, "inputVolumeToMniTransform.h5")
    ori_mrk = find_one(root, "oriVesNet_Name.mrk.json")
    new_mrk = find_one(root, "newVesNet_Name.mrk.json")

    row: dict = {
        "case_id": root.name,
        "path": str(root),
        "has_volumeInMni": vol is not None,
        "has_interpTOF": itof is not None,
        "has_seg": seg is not None,
        "vessel_seg_name": seg_name,
        "has_oriVesNet_Name_mrk": ori_mrk is not None,
        "has_newVesNet_Name_mrk": new_mrk is not None,
        "has_transform_h5": h5 is not None,
        "volume_bytes": vol.stat().st_size if vol else 0,
        "seg_bytes": seg.stat().st_size if seg else 0,
        "h5_bytes": h5.stat().st_size if h5 else 0,
        "status": "OK",
        "note": "",
    }

    if not vol or not seg:
        row["status"] = "FAIL"
        row["note"] = (
            "缺少 volumeInMni.nrrd 或血管分割 .seg.nrrd "
            f"（已尝试: {', '.join(_VESSEL_SEG_CANDIDATES)}）"
        )
        return row

    if vol.stat().st_size < 1024 or seg.stat().st_size < 32:
        row["status"] = "FAIL"
        row["note"] = "关键文件过小，疑似损坏"
        return row

    if sitk_check:
        info = try_sitk_volume(vol)
        if info:
            row["volume_sitk"] = json.dumps(info, ensure_ascii=False)
            exp = (182, 218, 182)
            if tuple(info["size_xyz"]) != exp:
                row["note"] = (
                    row["note"] + f"; 尺寸非预期 {info['size_xyz']} (期望 {list(exp)})"
                ).strip("; ")
        else:
            row["volume_sitk"] = ""

    if not h5:
        row["note"] = (row["note"] + "; 无 inputVolumeToMniTransform.h5（若仅需 MNI 体数据可忽略）").strip(
            "; "
        )

    if itof is None:
        row["note"] = (row["note"] + "; 无 interpTOF.nrrd（native 体素链无法从本目录导出 volumes）").strip("; ")

    return row


def iter_case_roots(split_dir: Path) -> list[Path]:
    if not split_dir.is_dir():
        return []
    return sorted(p for p in split_dir.iterdir() if p.is_dir())


def main() -> int:
    ap = argparse.ArgumentParser(description="Fudan 解压结果质检")
    ap.add_argument(
        "extracted_root",
        type=Path,
        help="含 train/ 与 test/ 的 extracted 根目录，例如 fudan_nnunet_staging/extracted",
    )
    ap.add_argument(
        "-o",
        "--output-tsv",
        type=Path,
        default=None,
        help="写入 TSV 报告路径",
    )
    ap.add_argument(
        "--sitk",
        action="store_true",
        help="用 SimpleITK 读取 volumeInMni.nrrd（需 pip install SimpleITK）",
    )
    args = ap.parse_args()
    root = args.extracted_root.resolve()
    if not root.is_dir():
        print(f"ERROR: 目录不存在: {root}", file=sys.stderr)
        return 2

    rows: list[dict] = []
    for split in ("train", "test"):
        sd = root / split
        for case in iter_case_roots(sd):
            r = scan_case(case, sitk_check=args.sitk)
            r["split"] = split
            rows.append(r)

    # 固定列顺序
    base_fields = [
        "split",
        "case_id",
        "status",
        "has_volumeInMni",
        "has_interpTOF",
        "has_seg",
        "vessel_seg_name",
        "has_transform_h5",
        "volume_bytes",
        "seg_bytes",
        "h5_bytes",
        "note",
    ]
    extra = ["volume_sitk"] if args.sitk else []

    w = sys.stdout
    writer = csv.DictWriter(w, fieldnames=base_fields + extra, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow({k: r.get(k, "") for k in base_fields + extra})

    if args.output_tsv:
        args.output_tsv.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_tsv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=base_fields + extra, extrasaction="ignore")
            writer.writeheader()
            for r in rows:
                writer.writerow({k: r.get(k, "") for k in base_fields + extra})

    fails = [r for r in rows if r["status"] != "OK"]
    if fails:
        print(f"\n质检汇总: {len(fails)}/{len(rows)} 例未通过（见 status=FAIL）", file=sys.stderr)
        return 1
    print(f"\n质检汇总: 全部 {len(rows)} 例关键文件齐全", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

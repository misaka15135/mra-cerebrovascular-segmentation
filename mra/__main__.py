"""Command-line interfaces for independent team handoffs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import nibabel as nib
import numpy as np

from . import acceptance, demo, m1, m4, s0
from .common import check_grid, read_json
from .handoff import Case, Graph


def parser():
    cli = argparse.ArgumentParser(prog="python -m mra", description="单例 TOF-MRA 固定程序")
    sub = cli.add_subparsers(dest="cmd", required=True)
    accept = sub.add_parser("accept", help="合成体模验收，检查交接、回放、回退和原网格导出")
    accept.add_argument("--case", type=Path, help="可选，指定一个新目录")
    example = sub.add_parser("demo", help="运行轻量合成样例和模拟回执")
    example.add_argument("--case", type=Path)
    example.add_argument("--input", type=Path, help="可选，仅读取单例 TOF 的中心窗口作演示")
    example.add_argument("--window", nargs=3, type=int, metavar=("R", "A", "S"))
    align = sub.add_parser("prepare", help="S0 生成对齐影像及空间记录")
    align.add_argument("input", type=Path)
    align.add_argument("--spacing", nargs=3, type=float, metavar=("R", "A", "S"))
    align.add_argument("--crop", nargs=6, type=int, metavar=("I0", "J0", "K0", "I1", "J1", "K1"))
    segment = sub.add_parser("segment", help="S0 冻结 P0 和 B0")
    backend = segment.add_mutually_exclusive_group(required=True)
    backend.add_argument("--demo", action="store_true")
    backend.add_argument("--probability", type=Path)
    backend.add_argument("--model-folder", type=Path)
    segment.add_argument("--fold", default="0")
    segment.add_argument("--checkpoint", default="checkpoint_best.pth")
    segment.add_argument("--tau", type=float, default=0.5)
    baseline = sub.add_parser("baseline", help="M1 首轮小分量筛查")
    baseline.add_argument("--deta", type=int, default=8)
    baseline.add_argument("--margin", type=int, default=3)
    baseline.add_argument("--connectivity", type=int, choices=(6, 18, 26), default=26)
    baseline.add_argument("--demo", action="store_true", help="启用模拟单体素清理")
    edit = sub.add_parser("edit", help="M1 处理 M2 或 M4 发来的 JSON")
    edit.add_argument("request", type=Path)
    check = sub.add_parser("check", help="只读检查 M2 图或 M2/M3 交接，返回图哈希")
    audit = sub.add_parser("audit", help="M4 规则筛查、导出草稿及待复核清单")
    replay = sub.add_parser("replay", help="离线回放同一病例的专家回执，复核候选和导出草稿")
    replay.add_argument("--run", required=True, help="病例 m4 目录下的演示运行号")
    for command in (check, audit):
        command.add_argument("--graph", type=Path, required=True)
        command.add_argument("--labels", type=Path, required=command is audit)
    audit.add_argument("--rules", type=Path)
    for stage in (align, segment, baseline, edit, check, audit, replay):
        stage.add_argument("--case", type=Path, required=True)
    return cli


def execute(args):
    root = args.case
    if args.cmd == "accept":
        return acceptance.run(root or Path("outputs") / datetime.now().strftime("accept-%Y%m%d-%H%M%S-%f"))
    if args.cmd == "replay":
        return m4.Audit.replay(root, args.run)
    if args.cmd == "demo":
        root = root or Path("outputs") / datetime.now().strftime("demo-%Y%m%d-%H%M%S-%f")
        if args.input:
            return demo.run_window(root, args.input, args.window or (64, 64, 32))
        if args.window:
            raise ValueError("--window requires --input")
        return demo.run(root)
    if args.cmd == "prepare":
        crop = [args.crop[:3], args.crop[3:]] if args.crop else None
        return s0.prepare(args.input, root, spacing=args.spacing, crop=crop)
    if args.cmd == "segment":
        return s0.segment(
            root,
            tau=args.tau,
            demo=args.demo,
            probability=args.probability,
            model_folder=args.model_folder,
            fold=args.fold,
            checkpoint=args.checkpoint,
        )
    if args.cmd == "baseline":
        return m1.Masks(root).baseline(
            deta=args.deta,
            margin=args.margin,
            connectivity=args.connectivity,
            expert=m1.demo_expert if args.demo else None,
        )
    if args.cmd == "edit":
        masks = m1.Masks(root)
        request = read_json(args.request)
        if request["source"] not in ("M2", "M4"):
            raise ValueError("directed requests must come from M2/M4")
        if "candidate" in request:
            img = nib.load(args.request.parent / request["candidate"])
            check_grid(img, masks.model)
            request["candidate"] = np.asarray(img.dataobj)
        return masks.review(**request)
    if args.cmd == "check":
        masks, graph = m1.Masks(root), read_json(args.graph)
        data = Graph(masks, graph) if args.labels is None else Case(masks, graph, read_json(args.labels))
        handoff = data.check_source()
        return dict(
            **data.refs(),
            checked="M2" if args.labels is None else "M2+M3",
            nodes=len(data.nodes),
            segments=len(data.segments),
            foreground_voxels=int(data.mask.sum()),
            demo=bool(
                masks.initial["demo"]
                or handoff["demo"]
                or graph.get("demo")
                or (args.labels is not None and data.labels.get("demo"))
            ),
        )
    rules = read_json(args.rules) if args.rules else {}
    return m4.Audit(root, rules=rules).run(read_json(args.graph), read_json(args.labels))


def main():
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8")
    cli = parser()
    try:
        result = execute(cli.parse_args())
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
        nib.filebasedimages.ImageFileError,
    ) as exc:
        cli.error(str(exc))
    if "segmentation" in result:
        result.pop("label_codes")  # the complete mapping is in export/result.json
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

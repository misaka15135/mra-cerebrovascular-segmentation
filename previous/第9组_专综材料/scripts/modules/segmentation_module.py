from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.common.utils import ensure_dir, require_file, run_command, setup_logger


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Module 1 wrapper for segmentation inference")
    p.add_argument("--input_mra", required=True, help="Single input MRA NIfTI")
    p.add_argument("--output_mask_dir", required=True, help="Output mask directory")
    p.add_argument("--segmentation_script", default="", help="Optional python script path for segmentation")
    p.add_argument("--segmentation_cmd", default="", help="Optional full shell-like command template")
    p.add_argument("--model_checkpoint", default="", help="Model path for segmentation script")
    p.add_argument("--case_id", required=True, help="Case id")
    p.add_argument(
        "--output_mask_name",
        default="{case_id}_mask.nii.gz",
        help="Output mask file template",
    )
    p.add_argument("--dry_run", action="store_true")
    return p


def resolve_output(output_dir: Path, case_id: str, template: str) -> Path:
    return output_dir / template.format(case_id=case_id)


def main() -> None:
    args = build_parser().parse_args()
    logger = setup_logger("module1")
    input_mra = require_file(args.input_mra, "input mra")
    output_dir = ensure_dir(args.output_mask_dir)
    output_mask = resolve_output(output_dir, args.case_id, args.output_mask_name)

    if args.dry_run:
        output_mask.touch()
        logger.info("Dry-run: created placeholder %s", output_mask)
        return

    if args.segmentation_cmd:
        cmd = [
            token.format(
                input_mra=str(input_mra),
                output_mask_dir=str(output_dir),
                model_checkpoint=args.model_checkpoint,
                case_id=args.case_id,
                output_mask=str(output_mask),
            )
            for token in args.segmentation_cmd.split()
        ]
        run_command(cmd, logger)
    elif args.segmentation_script:
        script = require_file(args.segmentation_script, "segmentation script")
        cmd = [
            sys.executable,
            str(script),
            "--input_mra",
            str(input_mra),
            "--output_mask",
            str(output_mask),
            "--model_checkpoint",
            args.model_checkpoint,
        ]
        run_command(cmd, logger)
    else:
        raise ValueError("Provide either --segmentation_cmd or --segmentation_script, or use --dry_run")

    require_file(output_mask, "module1 output mask")


if __name__ == "__main__":
    main()

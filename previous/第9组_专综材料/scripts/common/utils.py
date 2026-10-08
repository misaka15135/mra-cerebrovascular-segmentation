from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable


def setup_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(level)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def require_file(path: str | Path, desc: str) -> Path:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"{desc} not found: {p}")
    return p


def find_single_case_file(input_path: str | Path, case_id: str) -> Path:
    input_path = Path(input_path)
    candidates = [
        input_path / f"{case_id}.nii.gz",
        input_path / f"{case_id}_mask.nii.gz",
        input_path / f"{case_id}_multiclass.nii.gz",
    ]
    for c in candidates:
        if c.exists():
            return c
    matches = list(input_path.glob(f"{case_id}*.nii.gz"))
    if len(matches) == 1:
        return matches[0]
    raise FileNotFoundError(f"Cannot resolve single NIfTI for case_id={case_id} in {input_path}")


def run_command(
    cmd: Iterable[str],
    logger: logging.Logger,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
) -> float:
    t0 = time.perf_counter()
    cmd_list = list(cmd)
    logger.info("RUN: %s", " ".join(cmd_list))
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    result = subprocess.run(
        cmd_list,
        cwd=str(cwd) if cwd else None,
        env=merged_env,
        text=True,
        capture_output=True,
    )
    if result.stdout:
        logger.info("STDOUT:\n%s", result.stdout.strip())
    if result.stderr:
        logger.info("STDERR:\n%s", result.stderr.strip())
    if result.returncode != 0:
        raise RuntimeError(f"Command failed({result.returncode}): {' '.join(cmd_list)}")
    return time.perf_counter() - t0

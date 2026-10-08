#!/usr/bin/env bash
# Fudan .mrb 批量解压 + 日志 + 质检（优先 7-Zip，兼容 unzip）
# 用法（在 MRA_Merge 根目录）:
#   bash data/fudan/extract_mrb_qc.sh
#   CLEAN=1 bash data/fudan/extract_mrb_qc.sh   # 解压前删除该病例旧目录
# 环境变量可覆盖路径:
#   FUDAN_TRAIN FUDAN_TEST FUDAN_WORK

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MERGE_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

FUDAN_TRAIN="${FUDAN_TRAIN:-${MERGE_ROOT}/data/fudan/train}"
FUDAN_TEST="${FUDAN_TEST:-${MERGE_ROOT}/data/fudan/test}"
FUDAN_WORK="${FUDAN_WORK:-${MERGE_ROOT}/data/fudan/fudan_nnunet_staging}"
CLEAN="${CLEAN:-0}"

EX_TRAIN="${FUDAN_WORK}/extracted/train"
EX_TEST="${FUDAN_WORK}/extracted/test"
LOG_DIR="${FUDAN_WORK}/logs_extract"
REPORT_TSV="${FUDAN_WORK}/qc_extract_report.tsv"

pick_7z() {
  # p7zip 常见可执行名：7zz（官方包）、7z（部分发行版）、7za（独立版）
  if command -v 7zz &>/dev/null; then echo "7zz"; return; fi
  if command -v 7z &>/dev/null; then echo "7z"; return; fi
  if command -v 7za &>/dev/null; then echo "7za"; return; fi
  echo ""
}

SEVENZ="$(pick_7z)"

log() { printf '%s\n' "$*"; }

extract_one() {
  local mrb="$1"
  local dest="$2"
  local logfile="$3"

  mkdir -p "$(dirname "$dest")"
  if [[ "${CLEAN}" == "1" ]] && [[ -d "$dest" ]]; then
    rm -rf "$dest"
  fi
  mkdir -p "$dest"

  if [[ -n "$SEVENZ" ]]; then
    # -y 全部 yes；-bb1 显示警告（含 CRC）；-o 后无空格
    if ! "$SEVENZ" x -y -bb1 "-o${dest}" "$mrb" >"$logfile" 2>&1; then
      return 1
    fi
  else
    if ! unzip -q -o "$mrb" -d "$dest" >"$logfile" 2>&1; then
      return 1
    fi
  fi
  return 0
}

scan_crc_warnings() {
  local logfile="$1"
  grep -E "CRC Failed|Wrong checksum|ERROR: Headers Error|Unexpected end of archive|Can not open the file as archive" "$logfile" || true
}

mkdir -p "$EX_TRAIN" "$EX_TEST" "$LOG_DIR"

if [[ ! -d "$FUDAN_TRAIN" ]]; then
  log "ERROR: FUDAN_TRAIN 不存在: $FUDAN_TRAIN"
  exit 2
fi
if [[ ! -d "$FUDAN_TEST" ]]; then
  log "ERROR: FUDAN_TEST 不存在: $FUDAN_TEST"
  exit 2
fi

if [[ -n "$SEVENZ" ]]; then
  log "使用解压工具: $SEVENZ"
else
  log "未找到 7zz/7z/7za，将使用 unzip（建议: sudo apt install p7zip-full）"
fi

SUMMARY="${LOG_DIR}/summary.txt"
: >"$SUMMARY"

shopt -s nullglob
fail=0

process_split() {
  local split="$1"
  local src="$2"
  local exdir="$3"

  local f
  for f in "${src}"/*.mrb; do
    local b
    b="$(basename "$f" .mrb)"
    local dest="${exdir}/${b}"
    local logfile="${LOG_DIR}/${split}_${b}.log"
    log "[$split] 解压: $b"
    if extract_one "$f" "$dest" "$logfile"; then
      echo "OK	${split}	${b}" >>"$SUMMARY"
    else
      echo "EXTRACT_FAIL	${split}	${b}" >>"$SUMMARY"
      fail=1
    fi
    local warns
    warns="$(scan_crc_warnings "$logfile")"
    if [[ -n "$warns" ]]; then
      echo "CRC_OR_ARCHIVE_WARN	${split}	${b}" >>"$SUMMARY"
      log "  !! 日志中出现 CRC/校验警告，详见: $logfile"
      printf '%s\n' "$warns" | head -20
      fail=1
    fi
  done
}

process_split train "$FUDAN_TRAIN" "$EX_TRAIN"
process_split test "$FUDAN_TEST" "$EX_TEST"

log ""
log "解压摘要: $SUMMARY"
log "每病例日志目录: $LOG_DIR"
log ""

QC_PY="${SCRIPT_DIR}/qc_fudan_extracted.py"
if [[ -f "$QC_PY" ]]; then
  log "运行文件级质检（可加 --sitk 做体数据数值检查）..."
  qc_fail=0
  python3 "$QC_PY" "${FUDAN_WORK}/extracted" -o "$REPORT_TSV" || qc_fail=$?
  log "TSV 报告: $REPORT_TSV"
  if [[ "$qc_fail" -ne 0 ]]; then
    fail=1
  fi
else
  log "WARN: 未找到 $QC_PY，跳过 Python 质检"
fi

if [[ "$fail" -ne 0 ]]; then
  log ""
  log "存在失败或警告。常见原因:"
  log "  1) .mrb 在拷贝/网盘中损坏 → 请从原始介质重新复制该病例 .mrb 再解压。"
  log "  2) unzip 与 7z 对同一包均报 CRC → 几乎可判定源文件坏。"
  log "  3) inputVolumeToMniTransform.h5 报错但 volumeInMni.nrrd / Segmentation.seg.nrrd 完整 → 通常仍可走后续 NIfTI 转换。"
  exit 1
fi

log "全部完成。"
exit 0

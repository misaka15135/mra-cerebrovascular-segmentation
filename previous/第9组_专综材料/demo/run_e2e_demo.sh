#!/usr/bin/env bash
# 完整 E2E：M1 nnU-Net 分割 → M2 建图 → M3 GNN 标注 → M4 体素还原
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

CASE_ID="${1:-7001_TOF}"
PYTHON="${PYTHON:-python3}"
CONFIG="${REPO_ROOT}/config/e2e_demo_native_full.yaml"
INPUT_DIR="${REPO_ROOT}/data/demo_cases/${CASE_ID}"
OUTPUT_BASE="${REPO_ROOT}/outputs/e2e_demo"

NNUNET_DATA="${REPO_ROOT}/data/fudan/nnUNet_data"
export nnUNet_raw="${nnUNet_raw:-${NNUNET_DATA}/nnUNet_raw}"
export nnUNet_preprocessed="${nnUNet_preprocessed:-${NNUNET_DATA}/nnUNet_preprocessed}"
export nnUNet_results="${nnUNet_results:-${NNUNET_DATA}/nnUNet_results}"

if [[ ! -f "${INPUT_DIR}/${CASE_ID}.nii.gz" ]]; then
  echo "ERROR: demo MRA not found: ${INPUT_DIR}/${CASE_ID}.nii.gz" >&2
  exit 1
fi

if ! command -v nnUNetv2_predict >/dev/null 2>&1; then
  echo "ERROR: 请先 conda activate mra_env 并 pip install -r requirements.txt" >&2
  exit 2
fi
export NNUNET_PREDICT_BIN="${NNUNET_PREDICT_BIN:-$(command -v nnUNetv2_predict)}"

echo "==> Full E2E demo: ${CASE_ID}"
echo "    config: ${CONFIG}"
echo "    input:  ${INPUT_DIR}"
echo "    output: ${OUTPUT_BASE}/${CASE_ID}"

"${PYTHON}" "${REPO_ROOT}/scripts/orchestrator/run_e2e_pipeline.py" \
  --config "${CONFIG}" \
  --case_id "${CASE_ID}" \
  --input_mra_dir "${INPUT_DIR}" \
  --output_base_dir "${OUTPUT_BASE}"

echo ""
echo "OK. Key outputs:"
echo "  - ${OUTPUT_BASE}/${CASE_ID}/module1_segmentation/${CASE_ID}_mask.nii.gz"
echo "  - ${OUTPUT_BASE}/${CASE_ID}/module3_gnn_labeling/${CASE_ID}_nodes_labeled.csv"
echo "  - ${OUTPUT_BASE}/${CASE_ID}/module4_label_restoration/${CASE_ID}_multiclass.nii.gz"
echo "  - ${OUTPUT_BASE}/${CASE_ID}/e2e_run_report.json"

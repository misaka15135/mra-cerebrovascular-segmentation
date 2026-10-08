# WO-001 执行记录

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-09 · codex-root · 安装与验收完成

- 建立独立CPython3.10.20 .venv；复用已核SHA256的官方torch2.3.1+cu121 wheel。固定科学计算包并完成118依赖安装，pip check通过；所有取消/超时下载日志保留在artifacts/WO-001/environment/。
- RTX4070 CUDA张量与PyG SAGE前向通过，读取GNN的8输入/40输出、Dataset116分割checkpoint epoch957元数据；未找到原nnUNetTrainer_Vessel。完整M1未执行，相关材料由WO-002跟踪。
- 原M2→M3→M4处理64³合成分叉管树通过；shape/affine保留、mask外标签0、mask内有输出。只有工程接口意义，无临床正确性真值、无新增准确率。
- 7项unittest通过，17工单/12文献卡检查无错误；版本快照118包与offline dry-run一致，无修改需求。
- 证据：artifacts/WO-001/environment/report.json、pip-check.log、tests.log、project-check.json、lock-check.log；artifacts/WO-001/smoke/report.json与run_manifest.json；environment/installed_versions.json、requirements-lock.txt。
- 后续：不重跑已通过的工程检查；推进WO-004/005，再做真实输入基线与评价。

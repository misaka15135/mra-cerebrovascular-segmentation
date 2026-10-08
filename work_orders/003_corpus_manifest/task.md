# WO-003 · 全语料角色识别、重复候选与manifest

状态事实源：[ticket.json](ticket.json)。角色：data；优先级P0；依赖：WO-000。

## 目标

列出所有MRB/NIfTI，识别image/mask/曲线候选，核验同名重复并登记患者未知项。

## 验收

manifest含源路径/hash或指纹、来源/候选角色/审核状态；4同名候选逐项核对；空占位不当GT；不解压全部场景。

## 可写路径

- `src/mra/data/manifest.py`
- `tools/corpus_manifest.py`
- `tests/test_manifest.py`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-003/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。

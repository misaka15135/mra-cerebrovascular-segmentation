# WO-003 执行记录

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-09 · codex-root · 首轮语料审计

- 命令：bundled Python运行tools/corpus_manifest.py；不解压整个MRB。
- 198个资产：Fudan82、train77、test10、onlytof10 MRB和19 NIfTI。MRB读取NRRD头、语义JSON和ZIP目录，保留候选角色与空占位。
- 四个同名候选全包SHA256均不同，未据此判不同患者；patient_group=null、split未冻结。下一步由标签/空间工单处理语义覆盖与MRML变换；患者身份需在WO-007冻结前核对。
- 验证：3项角色测试通过（空分割/脑mask与模板/不同格式）。输出manifest.json、duplicates.json、summary.json位于artifacts/WO-003/initial/。
- 本工单完成资产级清单与重复候选审计；没有宣称全部数据已可训练。

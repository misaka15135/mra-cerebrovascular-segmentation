# 六月真实单例工程适配

`native_7001_v1.json` 使用保存的Dataset116 epoch957分割权重和原GraphSAGE权重，不训练。`tools/run_legacy.py` 提供两个入口：

```powershell
$env:PYTHONIOENCODING='utf-8'
.venv\Scripts\python.exe tools\run_legacy.py probe --config configs\legacy\native_7001_v1.json --output artifacts\WO-006\<新的probe-id>
.venv\Scripts\python.exe tools\run_legacy.py native --config configs\legacy\native_7001_v1.json --output artifacts\WO-006\<新的run-id>
```

每次要求独立新输出目录，且应先认领WO-006或另一个独立GPU工单并确认无重GPU进程。probe仅验证架构、权重和原计划patch有限前向，不能称真实端到端推理；native才从已核验MRB中提取interpTOF、跑分割适配与原M2/M3/M4。该interpTOF是已有插值导出，不称原始DICOM。

原nnUNetTrainer_Vessel缺失；官方加载入口的真实失败单独登记。适配按plans的PlainConvUNet构建，严格加载全部state_dict，无missing/unexpected key，并检查checkpoint与外部dataset一致；只允许训练batch_size字段差异（当前checkpoint=2，外部=1），其他plans差异拒绝。推理固定单tile，原patch80×192×160、spacing及归一化不改。严格兼容不证明与缺失trainer自定义forward/预处理等价，原trainer_equivalence=null。

使用官方SimpleITKIO保持nnU-Net轴顺序。Windows中文路径不兼容时，输入字节经hash核对后放入私有本地ASCII临时目录，输出拷回独立artifacts，临时目录退出时清理。不会上传临床数据。完整世界RAS节点坐标另存node_world_ras.csv，不将旧spacing-scaled x_mm当患者坐标，也不悄悄替换旧模型特征。

旧M2/M3/M4源码不改：包括gated_pooling_side和auto_complete的全局voxel近邻回填，原风险（空间左右、非等距距离、跨组件/未知填满）记录在报告，不能把预测作为代理真值。无参考语义输入，原mask不作为M1输入或输出；7001原训练成员关系未知，clinical_accuracy与patient_split为null。

每阶段最多1200秒，CPU线程4，CPU累积滑窗logits，GPU只跑tile；parent_process.json与process.json记录PID/时间/预算，下一轮先检查，不能重复启动。超预算只停止本runner自己的子进程树。run_manifest保存源/权重/配置/环境hash、快照映射、阶段命令与输出hash；工程完成须回读shape、affine、单位、范围、节点与mask关系。

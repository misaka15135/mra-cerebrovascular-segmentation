# 标签合同 v1

`legacy41_v1.json` 版本名为 `mra-legacy41-compatible-v1`：从六月41语义类表与实际40输出checkpoint构建，保留原class ID，单独记录model_index。依据文件SHA256在schema中，不使用 `class_id-1` 猜输出索引；RA1的class ID为23，但模型索引为21。

OTS为已识别但旧checkpoint不支持的22类，训练忽略；grid旧显示ID42永不进入语义监督。RSAT保留源名称并要求复核，不推测它等于RSTA。Common-38原定义缺失，mapping明确为null，不声称本字典等价。

归一化只strip、移除数字冒号前缀、大写并应用原已登记的 `OTS'→OTS`；不模糊合并OT/SSS等未识别串，不根据test标签频率建立类别权重或裁剪标签集合。

背景0仅用于经验证的非血管区域。缺失命名、未知token、grid、旧模型不支持类分别记录；稀疏target用-100忽略，coverage与conflict是独立布尔数组。冲突不会被后来的同类重复样本覆盖；已知但不支持类与可支持类碰撞也必须忽略。

运行标签审计：

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.venv\Scripts\python.exe -m mra.data.labels --manifest artifacts\WO-003\initial\manifest.json --schema configs\labels\legacy41_v1.json --output artifacts\WO-004\<新的run-id>
```

审计每个Name markup及同名配套VTK，记录数量匹配、原始/规范token、positionStatus、局部anchor冲突及候选点覆盖mask。输出文件夹必须新建，不能覆盖旧轮。隐藏/locked点可能是有效标注，不据visibility丢弃。多个markups或数量不匹配不能假设顺序配对。

点覆盖mask只是“可进一步核验的标签点”，329份名称与polyline数量匹配不证明语义顺序、parent transform、实际覆盖mm或体素精度；alternative new/ori、skel/vmtk不能相加当独立患者。临床空间/曲线配对和投影覆盖仍待WO-005与WO-004第二阶段，禁止直接训练。

`sparse_voxel_targets` 只合并已经核验物理空间后获得的整数IJK观察，不进行空间变换，也不提供临床投影半径。调用方必须把grid/empty转成None；输出保留语义ID，模型训练需显式映射至输出索引。

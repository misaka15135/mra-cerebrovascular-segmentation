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

点覆盖mask只是“可进一步核验的标签点”，329份名称与polyline数量匹配不证明语义顺序、parent transform、实际覆盖mm或体素精度；alternative new/ori、skel/vmtk不能相加当独立患者。WO-005和WO-004第二阶段已完成7001单例工程验证；全语料逐病例核验由WO-017继续，尚不能直接训练。

`sparse_voxel_targets` 只合并已经核验物理空间后获得的整数IJK观察，不进行空间变换，也不提供临床投影半径。调用方必须把grid/empty转成None；输出保留语义ID，模型训练需显式映射至输出索引。

## 临床曲线投影工程试点

`projection_v1.json` 冻结工程规则 `mra-proxy-projection-v1.2`，没有选定训练或评价主半径。沿真实polyline逐段密采样，按mask的6连通组件分组，使用每类最近采样点的毫米距离，并核验采样连线均在同一组件，降低临近血管间的错误传播。该离散保护不等于连续空间测地线保证；最近点连线不通过时不搜索第二近点，可能保守欠覆盖。

grid不是解剖证据；未知、空及旧模型不支持类只提供排除证据。曲线密采样越出mask或跨组件时，不产生正监督，其有效mask内部分仍作为排除证据，防止区域被邻近类接管。不同支持类相交或支持类与排除证据相交时永久忽略；所有无覆盖体素为-100，没有自动背景0。

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.venv\Scripts\python.exe -m mra.data.projection --validated-case artifacts\WO-005\20261009-0358-case7001-final --schema configs\labels\legacy41_v1.json --policy configs\labels\projection_v1.json --output artifacts\WO-004\<新的run-id>
```

输入必须通过空间报告和源文件hash验证；原mask解码、对齐后的完整payload也须与NIfTI一致。输出每个半径的target/coverage/conflict NIfTI及逐曲线排除记录，冻结实现、配置、环境和输入hash。

7001试点 `artifacts/WO-004/20261009-0458-proxy7001-v1p2/`：456795个mask体素，222条支持类输入曲线中213条保留、9条因密采样越出mask而待复核。

| 半径mm | 代理覆盖体素 | mask覆盖率 | 冲突体素 | 不确定参考排除体素 |
| --- | --- | --- | --- | --- |
| 0.3 | 52796 | 11.56% | 110 | 2181 |
| 0.6 | 175260 | 38.37% | 786 | 5903 |
| 1.0 | 305512 | 66.88% | 3922 | 7481 |

覆盖率不是准确率，冲突与排除计数可重叠；输入曲线累计5352.857mm，保留5121.426mm，可重叠，不能称独立血管总长。`clinical_accuracy=null`、`primary_radius_mm=null`、`training_ready=false`；半径选择须在WO-007患者隔离的开发数据中另行冻结。全语料与曲线复核登记交WO-017，不抹掉本次排除。

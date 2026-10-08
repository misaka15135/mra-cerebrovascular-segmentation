# WO-005 · 患者空间、裁剪网格与中心线对齐

状态事实源：[ticket.json](ticket.json)。角色：geometry；优先级P0；依赖：WO-003。

## 目标

完整NRRD方向/原点、NIfTI affine、LPS/RAS及MRML父变换对齐。

## 验收

1例真实image/mask/曲线一致；可逆点转换；旋转/反射/非等距/裁剪测试；未处理parent transform不能悄悄忽略。

本工单交付空间后端、全语料元数据清单与1例实测，不能宣称全部病例已完成临床配对。WO-004/006使用每个新病例前仍须执行validate。外部H5、非线性和旧兼容模式父变换拒绝，需后续Slicer适配工单；当前候选资产未发现附着父变换。

## 运行入口

```powershell
$env:PYTHONPATH='src'
$env:PYTHONIOENCODING='utf-8'
.venv\Scripts\python.exe -m mra.data.extract inventory --manifest artifacts\WO-003\initial\manifest.json --output artifacts\WO-005\<新run-id>
.venv\Scripts\python.exe -m mra.data.extract validate --help
```

validate显式提供bundle与image/mask/model/markup四个ZIP member及标签schema；不自动选new/ori、skel/vmtk替代版本。只提取必要mask，image读header，保留原空间与parent记录；新输出aligned_mask带mm单位与coded sform，中心线为世界RAS mm。NRRD读取F-order的IJK轴；多层segmentation、未声明且未授权的单位、未知坐标约定不静默猜测。

## 可写路径

- `src/mra/geometry/space.py`
- `src/mra/data/extract.py`
- `tests/test_space.py`

## 实施与记录

先读research协议并原子认领；输出到artifacts/WO-005/<run-id>/。首轮以一个可验证增量为界。追加log.md，完成必须记录真实产物。缺少专家真值/源材料登记阻塞；不要覆盖原数据或其他owner。

## 预算与停止

重GPU任务一次一个；训练先短跑并记录峰值、PID/checkpoint/日志。验证伤害不小于修正、持续无收益或超过预算则记录负结果；不盲目扩展。认领未完成依赖须失败。

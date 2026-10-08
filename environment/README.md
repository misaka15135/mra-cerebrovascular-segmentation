# 项目环境与软件

硬件审计：Windows、RTX4070 Laptop 8188MiB、驱动616.92，约64GiB RAM。主解释器为工作区 `.venv/Scripts/python.exe`，Python3.10；不要误用系统Conda的Python3.13。

## 复建方式

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\bootstrap.ps1
uv pip check --python .venv\Scripts\python.exe
.venv\Scripts\python.exe tools\smoke_legacy.py
```

bootstrap使用官方CUDA12.1的PyTorch2.3.1轮子，然后安装 `requirements.in` 的核心固定版本。本机实际复用了已下载的官方cp310 CUDA wheel，并核对SHA256；不需要另装CUDA Toolkit来运行该wheel。源码扩展以后若需编译再另建工具链。具体GPU兼容以实际测试为准；安装完成记录在 `installed_versions.json` 与自检产物，不能仅凭nvidia-smi认定可用。

旧requirements缺少skan、scikit-learn、SimpleITK、pynrrd、pyvista等实际依赖，已补齐；nnunetv2固定2.6.2以减少旧包API漂移。没有安装完整Conda新发行版、Linux/WSL或大模型权重；当前Windows足以先做解析与推理核验。后续确需Linux工具再独立工单安装。

核心约束 `requirements.in` 与完整快照 `requirements-lock.txt` 区分；快照由 `tools/freeze_environment.py` 根据实际安装生成，不包含本机wheel路径。bootstrap优先使用完整快照，跨机器先从官方index装相同CUDA torch，再安装完整快照。快照适用Windows CPython3.10，不声称跨平台通用。升级依赖在单独环境试验并更新版本/结果，不自动覆盖基线。

## 验证与运行范围

2026-10-09实际验收通过：118包兼容性检查、CUDA矩阵/PyG SAGE前向、两份权重读取、M2→M4合成管树；7项数据/工单测试通过，17工单/12文献卡一致性检查无错误。完整快照已生成。推理闭环只覆盖M2–M4，完整M1仍受下述缺口限制。

- `tools/environment_check.py`：关键导入、真实CUDA张量运算、PyG SAGE前向、两个checkpoint元数据及自定义trainer查找；结果 `artifacts/WO-001/environment/report.json`。
- `tools/smoke_legacy.py`：原包M2→M3→M4处理合成分叉管树，检查shape、affine、mask外标签为0；结果 `artifacts/WO-001/smoke/report.json`。不测临床准确率、不证明M1运行。
- `uv pip check`：包元数据依赖一致性。
- 完整旧M1仍需原 `nnUNetTrainer_Vessel`，提交包没有它。后续如采用plans构建严格权重加载的推理适配，必须注明只复用网络推理，不等于重现ThreeLoss训练；不把普通trainer别名冒充原trainer。

后续实测（WO-006，2026-10-09 06时）：plans-defined PlainConvUNet严格加载epoch957权重，7001 MRB原网格interpTOF→M1适配→原M2/M3/M4工程闭环通过，9项输出与8项溯源/回读检查通过。M1分配峰值约3.12GiB；原trainer等价性和临床准确率均null。中文路径下SimpleITK读取失败已通过私有ASCII本地暂存、字节hash及官方读写器修复。证据artifacts/WO-006/20261009-0558-native7001-v2/，使用说明configs/legacy/README.md。没有更改本环境版本或重训练。

## 3D Slicer

选择[官方稳定版5.12.4](https://download.slicer.org/)，SHA512记录在安装脚本。Windows官方[安装说明](https://slicer.readthedocs.io/en/latest/user_guide/getting_started.html)要求ASCII安装路径，因此实际安装于 `%LOCALAPPDATA%/Programs/MRA-Slicer-5.12.4`。安装脚本：`tools/install_slicer.ps1`。下载/核验/版本实测记录在WO-016。

MRB本身是ZIP，初期可用标准库只读目录、NRRD头和命名JSON；VTK由pyvista读取，无需马上安装SlicerVMTK。将来需要原场景交互审查时再按数据和任务装插件，不因历史提到VMTK就一次装全部。

实测记录：Slicer5.12.4已安装，官方SHA512匹配；隐藏运行脚本成功加载7001_TOF.mrb并记录体积/markup/segmentation和坐标。证据artifacts/WO-016/probe/report.json。场景解析通过不等于专家标注正确性已审核。

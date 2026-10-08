# 项目现状与证据审计

日期：2026-10-09。来源：当前磁盘源码、6 份报告/演示文稿本地文本提取、既有 `项目解读与术语入门.md`、数据包 ZIP 目录和抽样头信息。完整清单、文档提取及权重哈希在 `artifacts/audit/2026-10-09/`。尚未重现历史准确率。

## 1. 两代方案必须分开

| 维度 | 六月提交包：磁盘可见 | 十月七日汇报：仅报告可见 |
| --- | --- | --- |
| 分割 | Dataset116、fold0、checkpoint_best.pth；模型文件存在 | Dataset117/Fudan82、fold0、epoch596；本地未见对应权重 |
| 接口 | skeletonize + skan，分叉/端点作为图节点 | 计算段作为图节点，患者空间的几何和入口信息 |
| 命名 | 8 维特征，3 层 GraphSAGE，40 个训练输出类别 | Common-38 的段级 S0，3 种子集成 |
| 解码 | gated_pooling_side，邻域候选池和侧别规则 | E019 入口—分叉—远端路线联合选择 |
| 回填 | mask 内 KDTree 最近邻、边直线插值和投票平滑 | 段名映射为三维语义体素 |
| 已报告评价 | README/报告：test10 acc 0.8401、macro-F1 0.5589（gated） | held-out17：长度 Top-1 91.23%、Macro-F1 0.794、代理体素 acc 91.57% |

六月 `train_summary.json` 另记录 raw GNN test acc=0.827647、macro-F1=0.537482，train/val/test=62/10/10；它并非 gated 后结果。标签表 41 类，训练映射缺 ID22（OTS）而输出40类；Common-38 的完整映射尚缺。不得把40/41类节点指标与38类段/长度指标直接比较。

十月报告称 E019 相对 S0 长度 Top-1 +0.78 个百分点，17例13胜4负，病例 bootstrap 区间 +0.13～+1.40 个百分点；这是报告结论，缺少逐病例原始表、冻结划分和实现供本地审计。E021 出现伤害，E036/E038 测试保持 E019；保持不变不证明主动改名有效。

## 2. 现有代码构建与调用

旧包根目录为 `previous/第9组_专综材料/`。`scripts/orchestrator/run_e2e_pipeline.py` 解析 YAML，以当前解释器启动模块包装器；路径依该包根目录定位。新环境不必执行 Linux `.sh`，可直接调用 Python 编排。

| 路径 | 实际作用 | 关键检查 |
| --- | --- | --- |
| `config/e2e_demo_native_full.yaml` | M0关闭，M1真实推理，M2/M3/M4串联 | 依赖旧权重和41类字典 |
| `scripts/modules/nnunetv2_modelfolder_segmentation.py` | 调用 nnUNetv2_predict，设置3个nnUNet目录 | 自定义 nnUNetTrainer_Vessel 在提交包中缺失 |
| `scripts/core/graph_builder.py` | 3D骨架化、skan分支汇总、生成nodes/edges CSV | skan漏写在旧requirements；x_mm=index*spacing |
| `scripts/gnn/feature_factory.py` | 坐标归一化、度、长度、拓扑特征 | 旧权重特征8维，改变特征需要重训/适配 |
| `scripts/gnn/infer_gnn.py` | 从checkpoint构建SAGE/GCN/GAT，Top-5及校准 | 与训练映射一致，不偷换38类 |
| `scripts/gnn/gated_decode_lib.py` | 邻域池化和相对中线左右判定 | 正x对应L的约定依赖真实坐标；本包x_mm并非LPS |
| `scripts/core/propagate_labels.py` | 同标签端点间直线加种子，体素空间KDTree和平滑 | 弯曲血管、近邻跨管和非等距网格可能错误传播 |
| `scripts/fudan/` | VTK中心线、命名markup到监督的辅助代码 | pyvista等依赖未在旧requirements中列全 |
| `scripts/segmentation/nnunet/` | 仅本地评价扩展和__init__ | 不包含完整nnUNet训练框架或ThreeLoss训练器 |

代码审计确定的工程风险：完整 affine 未进入图节点患者位置；最近邻距离用 voxel index；端点间用直线而非真实中心线轨迹。它们是待量化风险，不是已证实导致某一病例失败的结论。先冻结旧版以供比较，再在新模块修复。

## 3. 数据实际结构

| 目录 | 磁盘数量 | 解释 |
| --- | --- | --- |
| `Fudan82_usable/` | 82 MRB | 可读ZIP场景包，含影像、分割、中心线和命名 |
| `Data0713_116/label_data4train/` | 77 MRB | 目录名为train；仍需患者身份与来源审计 |
| `Data0713_116/label_data4tst/` | 10 MRB | 现有保留测试目录，不用于模型选择 |
| `Data0713_116/onlytof_data/` | 19 NIfTI + 10 MRB | 裸NIfTI与场景混合；不能把29全部称为未标注影像 |
| 旧包demo | 1 NIfTI（7001） | 无同路径密集语义真值，先验收工程连通 |

抽样：7001与7011有 `interpTOF.nrrd`、`TOFSeg.seg.nrrd`、`newVesNet.vtk`、`newVesNet_Name.mrk.json`。新测试样例则是 `TOF.nrrd`、`TOFSeg.seg.nrrd`、`TOF_int_seg.nrrd`、`VN_skel/VN_vmtk` 及命名 JSON。必须按候选角色识别，而非固定一个文件名。

7001 `interpTOF` 尺寸733×733×327、约0.3mm，但方向为倾斜LPS基；血管分割为裁剪的518×610×327，原点不同；不能仅用数组形状或resize对齐。`Segmentation.seg.nrrd` 有1×1×1空占位，不能任取首个seg当血管GT。名称中包含r2c2等网格占位，需剔除。

Fudan82与train77的同名候选交集为7126、7127、7128、7142，共4例；全包SHA256核对均不完全相同，仍需影像内容指纹及患者核对，不能按包hash不同认定不同患者。没有同名不证明患者不重复。特别注意不同目录的7001～7010是否曾被旧模型用于训练/评测，未经核实不可作为全新测试。

完整资产级manifest已生成：198项（179 MRB、19 NIfTI），每个MRB登记影像/分割/中心线/语义候选角色、NRRD方向/原点/尺寸及空占位；患者group仍null、split未冻结。证据：artifacts/WO-003/initial/manifest.json、duplicates.json、summary.json。它是数据审计产物，不是训练集就绪证明。

## 4. 环境与证据缺口

本机：Windows、RTX4070 Laptop 8188MiB、驱动616.92、约64GiB RAM；D盘初始余量约145GiB。全局Python3.13.9，另有uv/Conda/Git。新建项目独立Python3.10环境，不修改全局Conda。

当前实测：Python3.10.20、torch2.3.1+cu121、nnunetv2 2.6.2；118包依赖一致，CUDA/PyG前向和两个checkpoint加载通过。六月分割checkpoint元数据current_epoch=957、trainer_name=nnUNetTrainer_Vessel；该trainer未包含在交付代码中。原M2/M3/M4处理合成分叉管树通过，保留shape/affine且mask外标签为0；这不证明患者物理特征使用正确或临床命名准确。3D Slicer5.12.4隐藏读取7001 MRB成功。

2026-10-09 06时补记：WO-006通过严格plans网络推理适配，将7001 MRB的interpTOF原网格跑至语义体积，463324预测血管体素、29种正输出；9项输出和8项溯源/回读检查通过，权重/代码/校准版本可审计。原trainer加载仍失败、架构适配不证明其forward/预处理或ThreeLoss训练等价；7001训练成员关系未知，无新临床准确率。旧auto_complete未知=0是全填充行为，非100%正确。下一步仍需全语料配对、患者去重和冻结评价。

必须补齐的材料：十月S0/E019实现、Dataset117 epoch596与3种子权重、Common-38规范、fold0～4患者清单与训练隔离证据、E037逐病例/逐类别结果、回填实现与参考投影容差、7056/7070错误复核材料、ThreeLoss原训练器。旧README源仓库尝试 `git ls-remote` 返回Repository not found；当前无法公开取回，不能推断仓库已删除或私有。

历史“72例测试Dice≈0.956”需核对它与训练72例是否重叠；未核实前不得作为独立泛化基线。十月已披露held-out17上的错误若用于本次路线设计，该集合后续只能作历史回归集，最终收益还需新冻结测试/外层CV。

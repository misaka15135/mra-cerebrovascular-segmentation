# 2026-10-09 · TopCoW多类拓扑实现定向核查

服务于WO-012直接体素对照与WO-013拓扑消融；不代表工单已开始训练。阅读层级是官方仓库的选定实现文件、提交模型dataset/plans与静态AST，没有阅读全文、复现训练或核验论文指标。

官方[仓库](https://github.com/NIC-VICOROB/CoW-multiclass-segmentation-TopCoW24)固定commit `e47cc66e9211d3dab8400ffac599c3523d0f08d9`；实际tree为`565402b19b0f5ac973722cb82665bb99d8ba4e7b`。API递归tree返回中的顶层sha对应所请求commit，commit API进一步核对两者，不能混称。所读11个文件的原文、来源URL和SHA256保存在`artifacts/WO-017/20261009-1041-cohort/research/source_manifest.json`；AST证据为`static_read_audit.json`。浏览工具目录页抓取失败，改用官方GitHub API/raw读取，无项目影像上传。

## 已读证据及迁移边界

| 项目 | 官方文件证据 | 本项目含义 |
| --- | --- | --- |
| 输入/类别 | Dataset801的dataset.json：单通道MRA、13个血管类加背景；Dataset802：单通道MRA、CoW二类；均声明numTraining=125 | 是提交配置声明，不能证明125独立患者或实际训练成员；CoW范围不同于全脑41类字典，逐类映射和缺失范围须另核验 |
| 资源 | Dataset801 plans的3d_fullres：batch2、patch[64,192,160]、spacing[0.5999994874,0.296875,0.296875]；requirements钉nnunetv2 2.1.2等 | 轴顺序以该plans/reader为准；不是本机8GB预算测量。本机2.6.2环境不升级/降级，不安装旧依赖或下载模型；以后相同预算短跑再决定patch |
| 损失 | trainer组合CE0.8、多类Dice0.8、binary Dice1、Skeleton Recall1，末级deep supervision权重0；ignore支持明确警告experimental | 只记录所读trainer默认值，不替代论文实验设置；现有代理ignore=-100需要各项损失统一覆盖mask |
| ignore缺口 | compound_losses.py的DC_SkelREC_CE_and_BinDC_loss存ignore_label，forward第130行起没有引用该属性或传loss_mask；静态AST计数分别false/0 | 未运行损失，不能声称实测异常；已足以拒绝直接把此类用于稀疏代理训练。需检查CE、Dice、binary Dice、骨架和deep supervision对未知的梯度 |
| 骨架来源 | SkeletonTransform以segmentation>0构造二值骨架，再两次dilation乘类别；未显式接收覆盖mask | CoW密集标签的操作不能自动转成代理拓扑真值；正数ignore也会污染骨架。须先定义可靠骨架监督与unknown边界 |
| 后处理 | src两文件：迭代expand_labels填二类mask，按体素数删除小组件，cdist/样条/ball连接同类断裂，final_check按邻接标签改写或删除组件 | 距离/体积没使用affine或spacing；异距、旋转、近邻不连通和病理/变异分支需保护。连通率提升不等于命名正确 |
| 入口可运行性 | run_postprocessing.py引用未声明的args.mode与log_file，调用fit_curve_all五参而定义四参 | 这是固定提交所读入口的静态接口不一致，未执行容器，也不推断作者最终实验无法运行；复现必须先定位实际入口 |
| 许可 | nnUNet/LICENSE为Apache2.0；所查树未见仓库根或src单独LICENSE，dataset.json无licence | 不能据此自动把自定义src或数据认定Apache许可；本轮仅本地阅读，不复制实现进项目或接受数据使用协议 |

## 转为最小消融的计划

先由WO-007冻结患者去重/开发划分和监督范围，再按既有工单推进，依赖不提前解除：

1. **WO-012阶段A**：TOF+自动预测mask两通道、小预算同骨干，masked DiceCE对照；ignore/空覆盖区域应梯度为零，全ignore无NaN，不能把未命名血管作背景。人工mask与自动mask输入分开登记，防止只评估理想输入。先短跑测本机峰值，保持8GB单GPU实验锁。
2. **WO-013阶段A**：同split、输入、骨干、种子和训练预算，仅增加masked binary/topology项，候选Skeleton Recall与既有clDice/cbDice；可靠二值mask监督和语义代理覆盖分别定义。先做未知梯度、稀疏断段、邻近不连通、异距及左右类别变换检查，再训练。未满足监督合同则记负结果，不强行启用。
3. **WO-013阶段B**：无修复对照与受影像/自动mask/毫米距离约束的局部修复。记录新增假桥、删支、左右交换、下游命名及KEEP/unknown覆盖，不沿用官方15体素/20体素阈值；阈值只由开发集取得。held-out17及7001工程回归不能反复调参后作独立测试。

本次补齐的是可执行前的接口与监督风险，不选定新最优模型、不宣称准确率提高。论文全文、训练实际预算/患者划分、src许可与CTA入口仍待核验。

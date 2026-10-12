# 固定候选工程交付与独立认证

2026-10-12，WO-025。采用WO-024合格预算确认轮seed20261012 best14912，SHA057cb7e5de2117f54336ad77671b1cf9f21bc29bb34db8efcb79ecd0805c0cc7；开发等权Top1 72.20%。不选跨seed最高开发分，不训练集成，不改阈值/损失/采样。结单68项证据artifacts/WO-024/20261012-closeout/verification.json。

首个工程验收用已开发病例84a802728e2fc9c5，只消费保留TOF影像及原网格元数据，程序实际推理仅NIfTI+冻结release，不读mask/曲线或按GT裁剪。与所有历史数据分栏，不能作新独立评测。预登记整个转换→推理→Slicer首例1200s墙钟，单GPU，推理子预算≤900s，Slicer使用余量；超时保留负结果/部分产物，不能盲目重训或扩大预算。

单命令入口tools/export_outcome_delivery.py，自动加载src，无需用户设置PYTHONPATH。5项针对性测试通过：TOF-only归一化/旋转shear与非等距矩阵、冲突qform/sform与非有限值拒绝、原始目录/已有输出保护、权重hash变化拒绝、真实positioned CPU滑窗及unknown/uncertainty语义回读。Slicer合成探针前两版发现独立Python无nibabel与无主窗口layoutManager为空，原失败保留；改为numpy/VTK+完整payload SHA和显式矩阵核验、显示操作条件执行。v3已在本机Slicer5.12.4成功：完整payload/affine、ACOMM/BA命名seg保存回读、scene.mrb自包含，证据artifacts/WO-025/20261012-synthetic-slicer-v3/prediction/slicer_report.json；非专家审核。

下一先核验首例native-grid五图/命名seg/自包含scene、耗时/峰值显存/输出hash；然后预登记一次固定test10历史回归（≤2h），不选择权重或阈值。其余已披露来源不称新独立测试。

独立认证仍未完成：临时约束组身份未认证，曲线/mask/代理未专家复核，原TOF部分interp且采集kernel未知；需要合适dense解剖真值与真正隔离队列才能证明最终三维精度。此为外部依赖子项，不阻塞有证据的工程交付。已知负结果：确认轮分割Dice与漏分恶化；unknown0不是确定，uncertainty未校准。不得用代理MacroDice冒充专家三维真值精度。

## 2026-10-12 首例实际通过与一次历史回归

首例整流程213.297s、推理123.172s、已分配GPU峰值0.1638GiB；733×733×327全网格生成699317血管体素、32个命名分段。19项输出hash/五图native-grid/Slicer完整payload-affine/scene.mrb核验通过，证据artifacts/WO-025/20261012-native-supervisor/verification.json。Slicer非专家判读，unknown0不表示确定。scene.mrb位于artifacts/WO-025/20261012-native-first/inference/prediction/scene.mrb。

一次历史test10（实际目录label_data4tst）固定十例、原historical_regression角色且与58/15病例ID不交叠，登记artifacts/WO-025/20261012-test10-supervisor/registration.json，整体7200s/各例900s，串行同冻结权重。预检查发现b06386b71e1a1c74状态native_processing_requires_review且无supervision；尚未推理前追加合同：十影像都推理，缺参考的精度null，十例总体均值null，显式九例条件均值/指标覆盖与十例0～1保守范围。原注册v1及KeyError负结果保留。不读参考裁ROI、不改权重阈值，不把九例均值包装十例或独立临床精度。待后台原任务结果；不为这次回归重训。

## 2026-10-12 工程已验收，独立认证未完成

一次固定批次321.141s、10/10推理完成；9可评价例条件曲线Top1 46.61%、二值Dice44.56%、30支持类macro18.17%。可用参考池化漏分33.41%、同名对侧错3.95%；十例总体Top1 null，未知一例导致均值范围41.95%～51.95%（非CI）。完整40类/逐例/逐曲线JSON、189项复核与源hash见artifacts/WO-025/20261012-closeout/report.md。首例真实Slicer scene与seg已完成，不再等待后台进程。

WO-025验收仅工程可用，权重/阈值未再改，历史已披露不称独立临床精度。WO-026 blocked记录身份/专家参考/空间复核缺口。查新下次2026-10-16，无新证据不重启GPU或重跑历史。

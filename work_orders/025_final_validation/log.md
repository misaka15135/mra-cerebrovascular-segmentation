# WO-025 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

2026-10-12 16时 · delivery-20261012：5项入口/空间/unknown/只读保护测试通过。首个合成Slicer探针发现其独立Python未装nibabel，import在错误处理之前失败导致隐藏进程仍存；核对本轮两个精确命令/PID后终止，仅保留原stderr与文件。改用CLI记录的uint16完整payload SHA和affine在Slicer的numpy/VTK内核回读，不安装新包。新探针另目录synthetic-slicer-v2，原负结果不覆盖；候选权重/阈值不变，尚未启动真实GPU验收。

合成Slicer v2已通过完整label payload/affine、命名seg导出与回读，但隐藏模式layoutManager=None导致resetSliceViews失败；原报告/seg保留。对显示操作增加layoutManager检查，v3另目录复核，模型/阈值不变。

2026-10-12 16时 · delivery-20261012：Slicer v3成功，真实5.12.4解析完整payload/旋转非等距affine与ACOMM/BA命名、seg保存回读、自包含scene.mrb，非专家判读。5项针对性入口测试及Python编译通过；独立Slicer仅使用原生numpy/VTK。首例84a802728e2fc9c5预登记整体1200s（推理≤900s，Slicer余量）及代码/release hash于native-supervisor/registration.json，已开发影像仅工程验证。实现/文档先本地提交，随后后台单GPU运行，不等长任务结束。

2026-10-12 19:53:20 Asia/Shanghai · delivery-20261012：后台controller真实PID 57628、推理worker 53336/launcher 70284命令及父子链已核验；当前1400/1575真实滑窗日志推进，run_manifest包含TOF-only输入hash/完整affine/release/命令/软件/权重，stderr无异常。启动证据native-supervisor/startup_evidence.json，source f7e7ffc/meta c17cba3；保留WO-025 GPU锁，整例1200s（含转换与Slicer）继续后台，下一唤醒不重复启动。


2026-10-12 20时 · delivery-20261012：native首例pipeline213.297s/推理123.172s，GPU已分配峰值0.1638GiB；19项实际输出hash/native-grid/32类Slicer seg及自包含scene核验通过。最初检索误写label_data4test导致空list，正确原目录label_data4tst。一次test10回归前预登记source/release/scope/10固定病例/7200s/单例900s；预检查发现b06386b71e1a1c74没有supervision（原native_processing_requires_review），KeyError发生在预检查、未运行GPU。原注册/脚本v1保存，先修订评估合同：全部10影像推理，缺参考病例精度null，10例总均值null，显式9例条件均值/10例范围与覆盖；不伪造真值、不删分母，不改权重阈值。

2026-10-12 20:06:15 Asia/Shanghai · delivery-20261012：后台controller真实PID 76872身份/命令核验，当前5/10病例阶段产物已完成、状态running/inference，stdout/stderr与动态子worker见runtime及process_history，不硬编码复用旧PID。登记7200s预算及冻结权重未变，启动证据test10-supervisor/startup_evidence.json，meta3d1f7f5。继续原后台串行任务，不等全部完成、不重启或改源码；下一检查完整10推理/9已知可评价+1null分母、资源/权重与报告后工程结单。保留025 GPU锁。


启动日志中的7200s带零宽字符；PowerShell char.Replace清理首次触发重载参数错误，日志与启动证据仍已保存。随后Python文本清理完成；仅日志格式，不涉及运行模型/注册/预算。

## 2026-10-12 20:50+ Asia/Shanghai · delivery-20261012 · 工程验收完成

ticket当前runtime completed、10/10，stdout HISTORICAL REGRESSION COMPLETE；原controller/推理/Slicer均退出，未杀进程。一次批次321.141s<7200s。最终189项只读验证通过（artifacts/WO-025/20261012-closeout/verification.json，可复跑verify.py）：全部10固定影像/角色、source/scope/release/权重/单例与总预算、原网格五图hash/完整affine、mask/label/unknown一致、40×42归因和9/10评价分母。已有首例19项Slicer/自包含scene成功及5针对性测试引用，未无意义重跑GPU。

负结果完整保留：历史9可评价条件Top1 46.6098%、二值Dice44.5619%，30支持类macro18.1683%；可用参考池化漏分33.4106%、同名对侧3.9475%。一个原参考空间需复核病例精度null，10例总体Top1 null；0～1未知病例形成41.9488%～51.9488%病例均值范围，非CI。病例/类别/域不同，不把与开发72.20%的差称单因素因果；无同历史对照，不宣称技术收益。依注册不改阈值、权重或反复回归，独立精度null。GPU已分配峰值最多0.1638GiB。

单命令工具/固定release/使用说明、真实32命名Slicer scene和seg已交付；报告artifacts/WO-025/20261012-closeout/report.md。仅验收工程，不能说最终临床目标完成。独立认证缺口已拆WO-026 blocked：身份关联/专家真值与参考空间复核证据，现有训练标注确实存在。不自动签/上传/扩训练。查新WO-015下次2026-10-16；无新外部证据保持安静，不重跑完成工单。完成证据后由本owner释放GPU工单锁。

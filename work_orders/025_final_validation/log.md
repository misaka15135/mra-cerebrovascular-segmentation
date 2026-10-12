# WO-025 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

2026-10-12 16时 · delivery-20261012：5项入口/空间/unknown/只读保护测试通过。首个合成Slicer探针发现其独立Python未装nibabel，import在错误处理之前失败导致隐藏进程仍存；核对本轮两个精确命令/PID后终止，仅保留原stderr与文件。改用CLI记录的uint16完整payload SHA和affine在Slicer的numpy/VTK内核回读，不安装新包。新探针另目录synthetic-slicer-v2，原负结果不覆盖；候选权重/阈值不变，尚未启动真实GPU验收。

合成Slicer v2已通过完整label payload/affine、命名seg导出与回读，但隐藏模式layoutManager=None导致resetSliceViews失败；原报告/seg保留。对显示操作增加layoutManager检查，v3另目录复核，模型/阈值不变。

2026-10-12 16时 · delivery-20261012：Slicer v3成功，真实5.12.4解析完整payload/旋转非等距affine与ACOMM/BA命名、seg保存回读、自包含scene.mrb，非专家判读。5项针对性入口测试及Python编译通过；独立Slicer仅使用原生numpy/VTK。首例84a802728e2fc9c5预登记整体1200s（推理≤900s，Slicer余量）及代码/release hash于native-supervisor/registration.json，已开发影像仅工程验证。实现/文档先本地提交，随后后台单GPU运行，不等长任务结束。

2026-10-12 19:53:20 Asia/Shanghai · delivery-20261012：后台controller真实PID 57628、推理worker 53336/launcher 70284命令及父子链已核验；当前1400/1575真实滑窗日志推进，run_manifest包含TOF-only输入hash/完整affine/release/命令/软件/权重，stderr无异常。启动证据native-supervisor/startup_evidence.json，source f7e7ffc/meta c17cba3；保留WO-025 GPU锁，整例1200s（含转换与Slicer）继续后台，下一唤醒不重复启动。


2026-10-12 20时 · delivery-20261012：native首例pipeline213.297s/推理123.172s，GPU已分配峰值0.1638GiB；19项实际输出hash/native-grid/32类Slicer seg及自包含scene核验通过。最初检索误写label_data4test导致空list，正确原目录label_data4tst。一次test10回归前预登记source/release/scope/10固定病例/7200s/单例900s；预检查发现b06386b71e1a1c74没有supervision（原native_processing_requires_review），KeyError发生在预检查、未运行GPU。原注册/脚本v1保存，先修订评估合同：全部10影像推理，缺参考病例精度null，10例总均值null，显式9例条件均值/10例范围与覆盖；不伪造真值、不删分母，不改权重阈值。

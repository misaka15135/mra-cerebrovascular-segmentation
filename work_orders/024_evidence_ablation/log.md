# WO-024 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

## 2026-10-12 · position-20261012 · 物理位置单因素实现与预登记

按tool next认领024，023已经done/无训练worker；coordinator/heartbeat在本轮，其他015和用户未提交文件不碰。新增完整affine的FOV归一化RAS位置3通道，整图center/extent仅输入影像几何，不用语义/参考mask。训练与image-only滑窗共用函数，padding清零。共同基线初值及torch随机状态精确保留，新增卷积通道零初始化；网络其余部分/损失/采样/阈值不动。旧checkpoint默认image-only加载保持兼容。旧运行source_snapshot不变，现新runner/infer路径已扩到本工单声明。

5项位置测试通过：旋转非等距全affine、等价翻转重索引与世界镜像、重叠位置/padding/平移、公共初值/RNG/有效新通道梯度、checkpoint及仅影像滑窗恢复（缺affine拒绝）；4项原模型/忽略标签/AdamW/空间导出兼容测试通过。

预登记固定18640步/5完整验证窗口，对应既有基线相同五轮，基线未验证尾部1393步不参与选择；wall双方上限7200s，暖缓存不能宣称算法效率收益。固定基线37 eligible类和15案例；单seed20261011，先独立两例20步/120s安全探针，不接续其权重至正式实验。具体配置ras_position_v1.json，≥1pp Top1、macro不降及配对CI要求保留；不承诺提升。

安全探针实际20步完成4.36s，GPU分配峰值0.386GiB；新坐标核训练后finite且非零、checkpoint恢复已测，无开发调参。正式候选hidden launcher70940/worker42968，现场1136实际优化步，新checkpoint1100步已保存；前100步病例/采样种类/有效与语义voxel数逐步与原基线完全相同，防止把采样变更混入单因素。初始loss candidate 5.986885071、baseline 5.986865997仅初值核验。输入/协议SHA匹配、seed/软件/source snapshot登记，source提交d2101b7c3478a3c050519b48b0272f1cb4088b4f。预算18640步/7200s，每3728完整验证15；正式从头同seed初始化、不恢复probe，误差收益尚未产生。证据startup_evidence.json/probe_verification.json；GPU工单锁保留跨后台，短锁收尾释放。

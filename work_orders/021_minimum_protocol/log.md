# WO-021 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

## 2026-10-11 · train-20261011 · 最小指标实施

与020缓存进行期间原子认领021（不同写路径），实现outcome_metrics及协议签收工具。主分母为支持曲线全部毫米长度，漏分/未知/背景算错；按物理边长≤0.3mm中点积分，full affine nearest采样。代理只coverage区域、无支持null并列eligible类别；二值参考另报。尚无模型精度。

test_outcome_metrics.py共6个手算测试OK：未知/漏分分母、全空null、非均匀曲线毫米积分、旋转非等距与邻近不连通、proxy ignore/支持类、病例等权与长度权重差异。无需bootstrap/HD95/ECE先开始短训。工程协议须在020实际交付后绑定manifest/classmap SHA，旧scope/proposal training_ready字段保持原字节。

020结done后已签artifacts/WO-021/20261011-minimum/engineering_protocol.json并验收本工单，数值测试6项OK。原协议供200步与恢复试验，历史不改；master合并后的相同逻辑协议另签artifacts/WO-023/20261011-train58-supervisor/engineering_protocol.json，绑定最终实际源码字节，供58/15正式worker使用。不是改变划分/阈值或重新调参。

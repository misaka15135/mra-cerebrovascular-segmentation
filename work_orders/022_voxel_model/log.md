# WO-022 工作日志

2026-10-11由WO-019创建outcome-v2工单；尚未执行，未训练、未产生成绩。后续每轮追加时间/owner/命令/证据/失败/下一步。

## 2026-10-11 · train-20261011 · 新模型实际训练与整幅输出

020/021验收后原子认领022并占gpu。实现单影像16/32/64通道轻量3D U-Net、二值/40类双head、AMP AdamW、有效mask BCE+Dice/coverage CE；无语义batch不给该head梯度（AdamW已有动量/衰减不更新），全空不更新。默认64³/batch1、0.5/0.25/0.25命名/未命名/随机采样；没有镜像、深监督、旧权重或真值推理提示。

4项模型测试OK：稀疏ignore梯度、已有AdamW状态的空语义head保护、全空跳步、checkpoint与旋转非等距网格sliding/export。命令train_outcome.py --manifest artifacts/WO-020/20261011-first-inputs/training_manifest.json --protocol artifacts/WO-021/20261011-minimum/engineering_protocol.json --cache artifacts/WO-020/20261011-first-inputs/cache --output artifacts/WO-022/20261011-pilot200 --ticket WO-022 --owner train-20261011 --mode pilot --cases 2 --steps 200 --max-seconds 1200；真实worker PID62964，200步exit0/约18.66秒（缓存核验计入，进程总启动时间另外），分配峰值0.3816GiB。

同8个固定patch首轮平均loss5.0761、末轮2.5163；不能比较第1与第200步作为相同样本（两步参考支持不同）。pilot权重SHA7d92bdba6a718ba14f46256250aae32ee4da89be40cc90a983b7d6121891869b，optimizer/scaler/RNG/source快照齐全。恢复原8patch坐标再训练5步到205，权重SHA86b41b83dd4e3aa43417a0679445ca6f414e51b82d10bfb65c91e5feda730f12；不是新的独立实验。

一例development_validation整幅733×733×327原网格image-only推理：1575tile、约42.63秒含导出，GPU峰值0.1648GiB；checkpoint恢复前后相同patch logits逐tensor一致，labels/mask/confidence NIfTI完整affine回读通过。语义使用最中心Gaussian tile，二值概率Gaussian均值；没有申请40个全体积CPU概率数组，<=8GiB设计。默认语义拒绝阈值0未校准，unknown=0不等于标签正确。

初步开发单例曲线长度Top1=0.021996、二值参考Dice=0.048918，效果很差，说明两例短跑不能直接用作最终模型；不调阈值掩盖，不当精度提升或独立结果。准备扩大58/15实际开发训练。code/runtime/权重/hash、数据划分和真实空间证据见artifacts/WO-022/20261011-full-probe/completion_evidence.json及development_probe_metrics.json。

PyTorch2.3.1 CUDA发出NLL/trilinear backward/maxpool backward非确定性警告；seed仍固定，但不保证训练逐位可重复，配置明确记录。首次200步代码未提交时已复制和按hash核验source_snapshot；后续正式训练在本地提交后启动。未改变冻结scope/partition/clinical输入。

# 稀疏代理的训练损失合同核查 · 2026-10-09

本轮使用CPU合成输入检查后续WO-012/013的标签、loss与空batch合同。没有改动冻结registry/源/config/环境，没有新模型训练、真实病例损失评价或临床准确率。

## 阅读依据与范围

定向读取[PyTorch 2.3 CrossEntropyLoss官方说明](https://docs.pytorch.org/docs/2.3/generated/torch.nn.CrossEntropyLoss.html)的类别索引公式与ignore_index参数；ignore依赖整数类别目标，平均分母为有效目标。读取本机nnunetv2 2.6.2的DC_and_CE_loss forward、SoftDiceLoss/MemoryEfficientSoftDiceLoss及robust CE选段，源快照和SHA见artifacts/WO-017/20261009-1344-cohort/research/source_manifest.json。未阅读论文或完整trainer，未升级依赖；初次stable文档重定向，改用本机对应2.3版本，未把最新站点当本机版本。

AdamW 2.3文档网页工具访问Internal Error，未读该页；改读[官方v2.3.1源码](https://raw.githubusercontent.com/pytorch/pytorch/v2.3.1/torch/optim/adamw.py)算法、_init_group及single-tensor权重衰减/动量选段，并核本机对应方法。原探针输出read_level描述原计划文档，实际来源更正独立保存在empty_optimizer_source_review.json，绑定原report SHA，不抹掉原产物。不是全文复现或模型论文，未重复每周全量查新。

## 21项标签与梯度检查

旧schema有40个语义输出且没有背景通道。ACOMM legacy1→model0、RA1 legacy23→model21、RVA legacy40→model38，显式40类映射双射。不能统一legacy-1：OTS legacy22不在输出会使后续索引错位。RSAT原名/legacy37/model35及review_required标志独立保留；本探针映射数字不批准其临床语义或释放review。新体素头若另加显式背景，必须另冻结映射，不把旧第0类约定照搬。

coverage & ~conflict & ~excluded决定本合成例有效目标；未覆盖保持-100，受监督OTS/unknown/float拒绝。普通mask乘法不拯救NaN logits，非有限logits先拒绝。有效loss/gradient有限，未知/冲突/排除位置gradient精确0；把ignore位置logits改为[-100,100]不改变loss和有效梯度，补ignore空间padding也不改变loss。

本机普通CE全ignore得到NaN；组合DC_and_CE的CE跳过而Dice返回-1，零梯度不等于loss为0。合成guard返回可微0并显式过滤空病例；混入一个空病例后有效loss/gradient不被按batch人数重缩放。SoftDice与MemoryEfficientDice在该CPU float64例的masked loss/梯度等价，不外推AMP/DDP/深监督。

直接按公式检查：do_bg=True包含全部40通道Dice；do_bg=False切去通道0的直接ACOMM Dice项，不能以参数名猜背景。它不代表ACOMM通道所有间接softmax梯度也消失。未来背景头只有明确映射后才可决定do_bg。

21项全部通过，PID60396、3.782秒、采样RSS395522048字节；脚本SHA4045390ab0c9e69b4923485fcf4c15ca5222f78f7727739f9d9fa81c8e6e44a0。masked_loss_review/process/stage记录命令、seed20261009、torch2.3.1+cu121、schema/sourceManifest SHA、指标及局限。production_loss_ready=false。

## 空batch优化器的3项检查

CPU单标量AdamW探针实测：零梯度仍因weight_decay产生0.001参数变化；已有动量、weight_decay=0时零梯度step仍产生约0.00670058变化且step计数递增。显式不调用backward/optimizer.step时参数和optimizer state保留。lr/decay仅为合成fixture，不是训练超参数选择。3检查通过，PID60336、13.344秒、采样RSS437575680字节，empty_optimizer_review/process及source_review绑定实际出处。这里只有3次合成标量step，没有临床模型训练。

## 最小实施与消融验收

WO-007冻结输入/映射/弱监督范围后，WO-012先实现受控的masked DiceCE基线：逐batch记录有效体素和有效病例数、unknown与review状态；全空batch跳过参数更新并明确AMP scaler/scheduler/DDP计步，不能只返回0后照常step。非空batch按明确病例/体素分母统计，训练与验证一致；旧40头与新背景头分别版本化。深监督每尺度同步target/coverage/conflict/excluded并核空标签、细支丢失和未知，不能只对全分辨率施ignore。

同split/backbone/seed/budget下先建立masked DiceCE，再WO-013拓扑消融。拓扑骨架必须遵守ignore/coverage，不能从未标注或排除区域构造正骨架；是否选择某类空支持Dice政策需开发集冻结，不能从本合成指标挑最优模型。当前是后续验收合同，未修改未认领的模型工单或提前解除依赖。

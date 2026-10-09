# 稀疏代理的深监督下采样核查 · 2026-10-09

本轮为WO-012/013准备多尺度监督验收。首个弱监督体素基线拟只使用全分辨率masked损失，深监督另作消融；尚未接入生产模型或训练，不代表已选出更准确的模型。

## 阅读层级与来源

完整读取本机batchgeneratorsv2 0.3.6的DownsampleSegForDSTransform和nnunetv2 2.6.2的DeepSupervisionWrapper两个小文件；仅阅读nnUNetTrainer的scale、权重和transform选段。transform按round(input_shape*scale)输出shape，使用nearest-exact，并把单位scale返回为原tensor引用。wrapper使用zip对齐各输出/目标，没有强制等长。

PyTorch2.3 interpolate网页工具访问Internal Error；实际改读[官方v2.3.1 functional源码](https://raw.githubusercontent.com/pytorch/pytorch/v2.3.1/torch/nn/functional.py)的interpolate说明选段及本机相同说明：nearest-exact与nearest是不同模式，align_corners只适用于线性类模式。没有阅读全文、完整trainer或复现训练，未升级环境、复制库实现进src或重复每周查新。完整快照不表示完整阅读。

源SHA与版本：artifacts/WO-017/20261009-1444-cohort/research/source_manifest.json。DS transform SHA3f2e65c3fe4f460a658b71fc3f37fa0660ddfdc1b84120ea184c1687230925ee，wrapper SHA41fd5993faaf3e482ed370bd2af97b6cb943bb59a92cc48f7712802283325a9d；trainer/torch各自SHA在manifest。

## 22项合成合同检查

实际调用本机transform：2×2×2输入中相同的单体素ACOMM标签，放在(0,0,0)时下采样消失，平移到(1,1,1)时保留。dtype/−100哨兵保留不等于细支或排除区域保留；未被采到的排除标记同样可能消失。5×5×5乘0.5在该实现中round为2×2×2。nearest-exact是代表点采样，这些结果不证明它一般错误或临床性能变差，也不证明所有粗单元具有完整标签覆盖。

独立artifact-only cell-consensus探针采用可整除整数块，要求整个块已覆盖、类别一致，任何conflict/excluded使粗目标−100并保留OR标志。验证完整同类块、部分覆盖、混合类别、冲突、排除、全未知和model0=ACOMM；float/越域index/非整除尺寸明确拒绝。该保守策略会丢弃部分/细支粗监督，不能当已经最优的生产pyramid，未用于任何临床场景。

另证实trilinear对类别0/2能得到不存在的类别1，不能用连续插值再转整数创建分类标签。30度斜切/0.3、0.6、1.2mm非等距合成affine验证块中心网格A'=A D，其中D尺度为整数块大小、偏移(f−1)/2；这是几何块中心，不是nearest-exact实际选中的源代表点，更不是临床患者网格重写。未导出或用粗NIfTI覆盖原图。

实际wrapper的3输出/2目标合成例静默zip截短，loss=3而完整目标为5.25；这是不匹配输入诊断，不声称本机trainer真的产生不匹配。独立严格guard要求head/target/weight等长、权重有限非负且有正权，验证全空粗head零梯度而有效全分辨率仍有梯度。固定(.75,.25)仅合成fixture，空head权重是否重归一化尚未採用或调参；需要明确记录有效head、支持数、固定分母及计步。

22项通过，PID40240，3.516秒，采样RSS373518336字节，600秒/8GiB预算；deep_supervision_probe.py、review/process/stage记录脚本/schema/sourceManifest SHA、命令和指标。CPU合成、seed null（无随机输入）、weights/split/clinical_accuracy null，production_deep_supervision_ready=false。没有GPU/AMP/DDP或优化器/临床训练。

## 下一最小消融

WO-007冻结后，WO-012先全分辨率masked DiceCE，与DEC-021/022的镜像默认关闭、显式语义通道及空batch跳过更新一致。开启深监督作为下一独立配置：相同数据/split/backbone/seed，记录辅助head参数、资源与额外计算，不能自动称相同完整网络或相同实际耗时。比较原代表点采样、保守cell-consensus或全分辨率辅助loss前，需冻结各尺度有效支持/未知/排除、粗head空支持处理和长度/权重合同。

指标同时报告逐尺度支持损失、细支与左右混淆、未知/冲突保留、命名主目标与代理次级指标。非整除/fractional scale、partial cell、坐标、loss统计和AMP/DDP均是生产验收缺口。单个合成相位、代理覆盖或训练loss不能用于选择最终准确率胜者；本轮只记录可证伪的后续实验，没有改动未认领的模型工单或解除训练依赖。

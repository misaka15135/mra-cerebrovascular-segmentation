# 首次工程训练协议 outcome-v2-engineering-1

数值实现src/mra/evaluation/outcome_metrics.py；工具freeze_engineering_protocol.py另签绑定manifest/classmap/scope/partition的协议，不修改历史training_ready字段。

首跑仅两例development_train，固定patch检验可学习性，不用于证明泛化；准备的一例validation仅作输出探针，不进入optimizer。后续58/15开发选epoch使用病例等权曲线mm长度Top1，漏血管/unknown/背景皆计错；并列选更早epoch。

参考曲线每边按≤0.3mm间隔等长中点积分，用完整affine最近邻读取。代理accuracy/MacroDice仅有覆盖有效体素、无支持类null并列eligible名单；二值mask同报Dice/recall，不能混称密集专家真值。空参考null并报排除数，不计满分。拒绝不能缩主指标分母。

固定支持类表由WO-020产生；半径0.6mm、seed20261011。首跑不要求bootstrap/HD95/ECE/topology全套，未知不当背景，推理不接reference条件。当前临时约束组不认证患者独立。

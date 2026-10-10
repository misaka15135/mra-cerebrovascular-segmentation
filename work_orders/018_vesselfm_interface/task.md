# WO-018 · vesselFM固定权重与三维空间接口对照

状态事实源：[ticket.json](ticket.json)。角色model；P2；依赖WO-006、WO-007、WO-008。只在首个段级基线后作分割接口候选，不替代主线。

## 目标与依据

LIT-014/20261010_vesselfm_audit：官方二类模型默认回退all权重含作者评价集，writer遗漏origin/direction（6项真实函数合成检查）。固定上游版本与病例来源，检验血管mask改变是否传到最终命名；不把二类模型冒称41类解剖模型。

## 输入与输出

WO-007冻结开发范围、已有TOF/二值参考/曲线真值层级；一个显式合法研究用途权重SHA，官方代码commit/HF revision/source dataset证据；独立环境版本快照。输出artifacts/WO-018/<run-id>/，完整原保存网格affine、model-grid采样、回写、自动mask和命名指标。

## 实施及验收

1. 核查研究用途许可和上游训练集/本地重叠，不能自动签署人类临床协议；优先base，all只能作另记污染风险的消融，不因base名称断言独立。关闭所有加载异常的在线默认回退，强制文件/revision/SHA。
2. 隔离依赖到software/vesselfm-env/，不升级冻结.venv；先做无权重的斜轴/非等距/父变换/中文路径空间回写检查。回写完整origin/direction，影像线性、mask nearest，原采集真实性仍未知，不把保存网格叫raw。
3. 固定seed404，阈值0.5先遵官方，batch1/128³单例开发探针；测GPU/RAM/耗时，目标GPU6GiB，必要时ROI96作为预算调整单独记录；不复现官方batch8预算。CPU聚合减少全体积GPU占用。
4. 首次用WO-007预定开发病例，冻结M2/M3/M4命名模块、标签/参考/后处理，与现有分割器单因素对照；报告二类Dice/clDice与段命名、回填/未知/资源，代理语义指标只在coverage。test10/held-out17仅回归，不调阈值。
5. 完成有weights/source/config/env/命令/PID/checkpoint/hash和逐病例对照；若空间失败或无下游收益记录负结果。未训练/未复核不得声称准确率提升。

## 独占路径与预算

src/mra/models/vesselfm_adapter.py、tools/vesselfm_probe.py、configs/vesselfm/、environment/vesselfm/、software/vesselfm-env/、tests/test_vesselfm_adapter.py、artifacts/WO-018/。工具原子认领后编辑。GPU单实例，首次600秒/CPU8GiB/GPU目标6GiB/D盘余30GiB；资源超限停止、保存日志，下一轮接续不重启。同意研究使用不等于临床部署；本轮只设计，尚未认领/执行。

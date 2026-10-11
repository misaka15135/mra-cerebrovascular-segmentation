# WO-022 · 搭建自主轻量双头三维网络与推理入口

## 目标与依据

建立独立于旧权重、旧trainer和图路线的TOF→三维分割与命名闭环。
依据用户2026-10-11无需复现历史方案的授权；共同设计合同见[model_contract_v2](../../research/model_contract_v2.md)。历史实验/标签约束保留。

## 接口、依赖与分工

依赖：WO-020, WO-021；角色model；resource=gpu；owner由工具原子认领。输入为已冻结scope/partition及上游工单带hash交付，原输入只读。可写路径以ticket.json为准，公共文档持coordinator；可写本工单task/ticket/log是默认工单责任。
输出：共享encoder的轻量3D U-Net、血管/语义双head、masked loss、AMP训练和native-grid滑窗推理CLI；小例可保存/恢复checkpoint。
非目标：复现六月/十月论文数字、补齐旧trainer、把代理当专家真值；角色仅预留，不自动创建Agent。

## 实施

先batch1/64³/base16、仅全分辨率loss；血管BCE+Dice、语义masked CE，从WO-020连续类表读取。预算探针后再定patch，记录真实峰值。推理只给影像，不接参考mask/曲线；导出标签、mask、unknown/confidence及完整affine。

## 验收与必要验证

两例真实patch前向/反向与最多200步短跑；loss有限、ignore无语义梯度、双任务全空不更新权重/optimizer/scheduler；复读checkpoint预测一致；非identity affine输出回读通过；预算和CLI可中止可恢复。
使用.venv/Scripts/python.exe、UTF-8；每次实验登记输入/划分/版本/hash/seed/命令/软件/资源与失败，产物放artifacts/WO-022/<run-id>/。没有产物不得结done。

## 预算与停止

GPU一次一个，资源目标≤6GiB分配峰值；首探针≤20分钟/200步、CPU≤8GiB。OOM缩patch/通道并记录新配置，不重复启动同进程。
loss NaN/空间错误/参考泄漏立即停止；完成为工程模型可运行，不能写精度提升。
每小时完成一个有界增量；跨时任务保存worker PID、stdout/stderr、checkpoint、预算和锁，后续唤醒只接续。日志追加而不抹掉负结果。

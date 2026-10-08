# WO-016 执行记录

## 2026-10-09 · codex-root · 初始化

- 已建立目标、依赖、路径和验收。
- 状态：todo；实际执行结果后续追加。

## 2026-10-09 · codex-root · 官方软件安装完成

- 初次item下载中断curl18；range请求未正确满足error8。读取官方Kitware元数据并切换file接口，8连接恢复下载。
- 官方SHA512完整匹配。隐藏安装到C:/Users/misak/AppData/Local/Programs/MRA-Slicer-5.12.4，避免官方Windows中文安装路径限制。
- Start-Process Hidden PID66436运行tools/slicer_probe.py；Slicer报告5.12.4、加载7001_TOF.mrb成功，3个标量体、3个markup，保留IJK-to-RAS与父变换信息。
- 证据：artifacts/WO-016/probe/report.json、stdout.log、stderr.log；禁用CLI模块导致CropVolume依赖警告和旧场景Reformat警告，但本轮解析通过，未依赖这些功能。
- 仅软件/场景解析核验，没有临床专家解剖复核。

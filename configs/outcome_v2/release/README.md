# 本机研究版三维标注

默认冻结seed20261012、step14912的RAS位置双头网络；权重SHA256与代码/类别表/预处理合同由ras_position_v1.json绑定。文件均在本机。无需参考mask、中心线或旧模型。

在工作区PowerShell执行（影像须为有完整毫米物理坐标的单通道3D NIfTI）：

```powershell
.venv\Scripts\python.exe tools\export_outcome_delivery.py --image "D:\path\TOF.nii.gz" --output "D:\path\new_mra_output"
```

输出目录必须不存在。程序保护previous/Fudan82_usable/Data0713_116，不在原始输入目录写派生结果。默认GPU、总推理/导出预算1200s；可用--device cpu做接口调试，CPU大体积未承诺时限。输入必须保留完整FOV及正确affine；RAS通道按整幅影像FOV归一化，改变裁剪会改变位置输入。MRB原TOF场景导出NIfTI时保留物理矩阵；不是把NRRD体素索引当患者坐标。

prediction目录包括labels.nii.gz（0背景，40个已支持legacy解剖ID，65535 unknown）、vessel_mask.nii.gz、confidence.nii.gz、uncertainty.nii.gz、unknown_mask.nii.gz和anatomy.ctbl。uncertainty为预测血管内1-max softmax的未校准分数，血管外0不表示正确/有把握。固定语义拒绝阈值0导致unknown为空，不能当全部确定。报告含耗时、显存、权重/输出hash与命令。成功必须看上层report.json/runtime.json，文件存在不能单独代表完成。

生成Slicer命名分割及自包含场景：

```powershell
& "$env:LOCALAPPDATA\Programs\MRA-Slicer-5.12.4\Slicer.exe" --python-script "D:\path\new_mra_output\prediction\open_in_slicer.py"
```

脚本将自动加载TOF、命名分割，保存anatomy.seg.nrrd、scene.mrb及slicer_report.json。只想查看既有结果时在Slicer打开scene.mrb，或导入TOF与anatomy.seg.nrrd；Segmentation的3D按钮可显示血管表面。生成脚本第一次运行需原TOF仍在原路径；scene.mrb成功保存后包含影像及分割。保存已有scene/seg的脚本仅用于本机派生目录，重新运行前另选输出目录以保留证据。

当前开发曲线命名Top1约72.20%，不是独立临床三维体素准确率。两seed均改善命名，但确认轮二值Dice71.92%→67.11%、曲线漏分4.50%→6.06%退步；未专家认证的参考和患者隔离限制保留。WO-025工程已验收：首例32命名Slicer分段、完整payload/affine/自包含scene通过，整流程213.297s；最终189项验证通过。一次历史test10全部10影像推理，9可评价条件Top1 46.61%、二值Dice44.56%，另1例null，10例总均值null；这是历史回归而非独立临床精度。完整报告artifacts/WO-025/20261012-closeout/report.md；WO-026等待身份/专家参考认证。历史测试不用于阈值或模型调参。

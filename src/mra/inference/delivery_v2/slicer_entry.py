"""Copied beside slicer_job.json; run with Slicer --python-script, optionally hidden."""
import json
from pathlib import Path
import traceback
import hashlib
import numpy as np
import slicer
import vtk

folder = Path(__file__).resolve().parent
job = json.loads((folder/'slicer_job.json').read_text(encoding='utf-8'))
report = {'state':'failed', 'expert_review':False, 'version':slicer.app.applicationVersion}
try:
    volume = slicer.util.loadVolume(job['source'])
    label = slicer.util.loadLabelVolume(str(folder/'labels.nii.gz'))
    colors = slicer.util.loadColorTable(str(folder/'anatomy.ctbl'))
    label.GetDisplayNode().SetAndObserveColorNodeID(colors.GetID())
    expected = job['label_grid']
    actual = slicer.util.arrayFromVolume(label)
    data = actual.transpose(2,1,0).astype(np.uint16,copy=False)
    if list(data.shape)!=expected['shape'] or hashlib.sha256(data.tobytes(order='C')).hexdigest()!=expected['uint16_c_payload_sha256']:
        raise ValueError('Slicer label payload differs')
    matrix = vtk.vtkMatrix4x4(); label.GetIJKToRASMatrix(matrix)
    affine = np.array([[matrix.GetElement(i,j) for j in range(4)] for i in range(4)])
    if not np.allclose(affine, expected['affine'], atol=1e-5, rtol=0):
        raise ValueError('Slicer full affine differs')
    segmentation = slicer.mrmlScene.AddNewNodeByClass('vtkMRMLSegmentationNode','MRA anatomy (research)')
    segmentation.CreateDefaultDisplayNodes()
    segmentation.SetReferenceImageGeometryParameterFromVolumeNode(volume)
    if not slicer.modules.segmentations.logic().ImportLabelmapToSegmentationNode(label,segmentation):
        raise ValueError('Slicer label import failed')
    present = set(int(x) for x in np.unique(data) if x != 0)
    expected_names = {e['name'] for e in job['entries'] if e['legacy_id'] in present}
    seg = segmentation.GetSegmentation()
    names = {seg.GetSegment(seg.GetNthSegmentID(i)).GetName() for i in range(seg.GetNumberOfSegments())}
    if names != expected_names:
        raise ValueError('Slicer anatomical names differ: '+repr(names))
    if not slicer.util.saveNode(segmentation,str(folder/'anatomy.seg.nrrd')):
        raise ValueError('Cannot save Slicer segmentation')
    reread = slicer.util.loadSegmentation(str(folder/'anatomy.seg.nrrd'))
    reseg = reread.GetSegmentation()
    re_names = {reseg.GetSegment(reseg.GetNthSegmentID(i)).GetName() for i in range(reseg.GetNumberOfSegments())}
    if names != re_names:
        raise ValueError('Saved segmentation names changed')
    slicer.mrmlScene.RemoveNode(reread)
    slicer.mrmlScene.RemoveNode(label)
    if slicer.app.layoutManager() is not None:
        slicer.util.setSliceViewerLayers(background=volume)
        slicer.util.resetSliceViews()
    segmentation.GetDisplayNode().SetOpacity2DFill(.15)
    segmentation.GetDisplayNode().SetOpacity2DOutline(.8)
    if not slicer.util.saveScene(str(folder/'scene.mrb')):
        raise ValueError('Cannot save self-contained Slicer scene')
    report.update(state='completed', full_label_payload_equal=True, full_affine_equal=True,
                  segmentation_names=sorted(names), segment_count=len(names),
                  scene=str(folder/'scene.mrb'), clinical_accuracy=None)
except Exception:
    report['error'] = traceback.format_exc()
(folder/'slicer_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False),flush=True)
if slicer.app.commandOptions().noMainWindow:
    slicer.util.exit(0 if report['state']=='completed' else 1)

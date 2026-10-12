"""Single TOF NIfTI input, frozen model, native-grid local research delivery."""
import argparse
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import os
import json
import time
import traceback
import torch
import numpy as np
import nibabel as nib
from mra.inference.delivery_v2.release import load_release,read_tof,supplementary_maps,slicer_assets,validate_output
from mra.inference.outcome_predict import load_model,predict_image,export_prediction
from mra.data.labels import sha_file
from mra.training.atomic_io import save_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--release',type=Path,default=ROOT/'configs/outcome_v2/release/ras_position_v1.json')
    parser.add_argument('--device',choices=['cpu','cuda'],default='cuda')
    parser.add_argument('--max-seconds',type=int,default=1200)
    parser.add_argument('--owner',default=None)
    a=parser.parse_args()
    if a.max_seconds<=0:raise ValueError('Positive budget required')
    a.output=validate_output(a.output,ROOT)
    if a.owner:
        claim=json.loads((ROOT/'work_orders/.claims/WO-025/owner.json').read_text(encoding='utf-8'))
        if claim['owner']!=a.owner:raise ValueError('WO-025 owner differs')
    release=load_release(a.release,ROOT)
    a.output.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    runtime=lambda **kw:save_json(a.output/'runtime.json',dict(worker_pid=os.getpid(),budget_seconds=a.max_seconds,**kw))
    runtime(state='running',phase='input')
    try:
        source,image,affine,norm=read_tof(a.image)
        model,state=load_model(ROOT/release['checkpoint']['path'],device=a.device)
        cmap=json.loads((ROOT/release['classmap']['path']).read_text(encoding='utf-8'))
        if state['classmap']!=cmap or state['model_config']!=release['model_config'] or state['step']!=release['selected_step']:
            raise ValueError('Frozen checkpoint metadata differs')
        if a.device=='cuda':torch.cuda.reset_peak_memory_stats()
        save_json(a.output/'run_manifest.json',dict(release=release,release_sha256=sha_file(a.release),
            input=str(a.image.resolve()),input_sha256=sha_file(a.image),shape=list(image.shape),affine_ras_mm=affine.tolist(),
            normalization=norm,command=sys.argv,worker_pid=os.getpid(),source_sha256=sha_file(Path(__file__)),
            software={'python':sys.version.split()[0],'torch':torch.__version__,'cuda':torch.version.cuda,'numpy':np.__version__,'nibabel':nib.__version__},
            clinical_accuracy=None,reference_inputs=False))
        def progress(n,total):
            elapsed=time.monotonic()-start
            runtime(state='running',phase='inference',tiles=n,total_tiles=total,elapsed_seconds=elapsed)
            print('Tiles',n,total,flush=True)
            if elapsed>a.max_seconds:raise TimeoutError('Registered inference budget exceeded')
        result=predict_image(model,image,patch_size=release['patch'],overlap=release['overlap'],device=a.device,affine=affine,progress=progress)
        if time.monotonic()-start>a.max_seconds:raise TimeoutError('Registered inference budget exceeded')
        runtime(state='running',phase='export',elapsed_seconds=time.monotonic()-start)
        output=a.output/'prediction'
        report=export_prediction(result,affine,cmap,output,release['vessel_threshold'],release['semantic_threshold'])
        for name in ['labels','vessel_mask','confidence']:
            readback=nib.load(output/(name+'.nii.gz'))
            data=np.asarray(readback.dataobj)
            if not np.isfinite(data).all() or readback.shape!=image.shape or not np.allclose(readback.affine,affine,atol=1e-5,rtol=0):
                raise ValueError('Export payload/space invalid')
        report.update(supplementary_maps(result,cmap,output,affine,release['vessel_threshold'],release['semantic_threshold']))
        slicer_assets(output,a.image,cmap)
        report.update(state='completed',elapsed_seconds=time.monotonic()-start,clinical_accuracy=None,
                      peak_cuda_allocated_gib=torch.cuda.max_memory_allocated()/1024**3 if a.device=='cuda' else None,
                      weights_sha256=release['checkpoint']['sha256'],seed=release['seed'],selected_step=release['selected_step'],
                      output_hashes={p.name:sha_file(p) for p in output.glob('*.nii.gz')},slicer_verification='pending separate local Slicer run')
        if time.monotonic()-start>a.max_seconds:raise TimeoutError('Export exceeded registered total budget; partial outputs retained')
        save_json(a.output/'report.json',report)
        runtime(state='completed',phase='completed',report=str(a.output/'report.json'),elapsed_seconds=time.monotonic()-start)
        print(json.dumps(report,ensure_ascii=False),flush=True)
    except BaseException:
        runtime(state='failed',phase='failed',error=traceback.format_exc(),elapsed_seconds=time.monotonic()-start)
        raise


if __name__=='__main__':main()

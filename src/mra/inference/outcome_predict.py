"""Memory-bounded sliding windows; image-only inputs and complete native affine."""
from pathlib import Path
import json
import numpy as np
import torch
import nibabel as nib
from mra.models.refinement_v2.position_model import build_model,ras_channels

def starts(n,size,step):
    if n<=size:return [0]
    values=list(range(0,n-size+1,step))
    if values[-1]!=n-size:values.append(n-size)
    return values

def load_model(checkpoint,device='cuda'):
    state=torch.load(checkpoint,map_location=device)
    model=build_model(state['model_config']).to(device);model.load_state_dict(state['model'])
    model.eval();return model,state

@torch.inference_mode()
def predict_image(model,image,patch_size=64,overlap=.25,device='cuda',progress=None,affine=None):
    """Binary Gaussian mean; anatomy from most central tile, avoiding 40 full volumes.

    Central-tile semantic stitching is explicit; not class-probability averaging.
    Normalized image is the sole model input. Never crop using reference labels.
    """
    if image.ndim!=3 or patch_size<4 or not 0<=overlap<1:raise ValueError('Invalid inference grid/window')
    positioned=getattr(model,'position_channels',False)
    if positioned and affine is None:raise ValueError('RAS-position inference requires full image affine')
    shape=image.shape;step=max(1,int(patch_size*(1-overlap)))
    axis=np.exp(-.5*((np.arange(patch_size)-(patch_size-1)/2)/(patch_size/4))**2).astype(np.float32)
    weight=axis[:,None,None]*axis[None,:,None]*axis[None,None,:]
    weight=np.maximum(weight,1e-5)
    bsum=np.zeros(shape,np.float32);wsum=np.zeros(shape,np.float32)
    best=np.zeros(shape,np.float32);conf=np.zeros(shape,np.float32);classes=np.zeros(shape,np.int16)
    grids=[starts(n,patch_size,step) for n in shape];total=int(np.prod([len(x) for x in grids]));count=0
    for i in grids[0]:
        for j in grids[1]:
            for k in grids[2]:
                size=tuple(min(patch_size,n-a) for n,a in zip(shape,(i,j,k)))
                dst=tuple(slice(a,a+b) for a,b in zip((i,j,k),size));src=tuple(slice(0,b) for b in size)
                patch=np.zeros((patch_size,)*3,np.float32);patch[src]=image[dst]
                channels=patch[None]
                if positioned:
                    patch_affine=np.asarray(affine,dtype=float).copy()
                    patch_affine[:3,3]+=patch_affine[:3,:3]@np.array([i,j,k])
                    valid=np.zeros(patch.shape,bool);valid[src]=True
                    coords=ras_channels(patch.shape,patch_affine,image.shape,affine,valid)
                    channels=np.concatenate((channels,coords),axis=0)
                tensor=torch.from_numpy(channels[None]).to(device)
                with torch.autocast(device_type='cuda',enabled=str(device).startswith('cuda')):
                    out=model(tensor)
                bp=out['vessel'].float().sigmoid()[0,0].cpu().numpy()[src]
                cp,ci=out['semantic'].float().softmax(1).max(1)
                cp=cp[0].cpu().numpy()[src];ci=ci[0].cpu().numpy()[src]
                w=weight[src];bsum[dst]+=bp*w;wsum[dst]+=w
                better=w>best[dst];best_view=best[dst];class_view=classes[dst];conf_view=conf[dst]
                best_view[better]=w[better];class_view[better]=ci[better];conf_view[better]=cp[better]
                count+=1
                if progress and (count%50==0 or count==total):progress(count,total)
    bsum/=wsum
    return {'vessel_probability':bsum,'semantic_index':classes,'semantic_confidence':conf,'tiles':total}

def export_prediction(result,affine,classmap,output,vessel_threshold=.5,semantic_threshold=0.):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    mask=result['vessel_probability']>=vessel_threshold
    mapping=np.array([x['legacy_id'] for x in classmap['classes']],np.uint16)
    label=mapping[result['semantic_index']];label[~mask]=0
    label[mask & (result['semantic_confidence']<semantic_threshold)]=classmap['export_unknown']
    confidence=result['semantic_confidence'].copy();confidence[~mask]=0
    for name,data in [('labels',label),('vessel_mask',mask.astype(np.uint8)),('confidence',confidence)]:
        image=nib.Nifti1Image(data,np.asarray(affine));image.header.set_xyzt_units('mm');image.set_sform(affine,code=1)
        nib.save(image,output/(name+'.nii.gz'))
        readback=nib.load(output/(name+'.nii.gz'))
        if readback.shape!=data.shape or not np.allclose(readback.affine,affine,atol=1e-5,rtol=0):
            raise ValueError('Prediction physical grid changed on export')
    return {'shape':list(mask.shape),'vessel_voxels':int(mask.sum()),'unknown_voxels':int((label==65535).sum()),
        'tiles':result.get('tiles'),'semantic_stitching':'highest central Gaussian tile weight',
        'vessel_threshold':vessel_threshold,'semantic_threshold':semantic_threshold,'input':'TOF image only'}

"""Checkpoint + scalar TOF NIfTI only; reference labels are not an input."""
import argparse
from pathlib import Path
import numpy as np
import nibabel as nib
from mra.inference.outcome_predict import load_model,predict_image,export_prediction
from mra.data.training_inputs import save_json

def main():
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,required=True)
    p.add_argument('--checkpoint',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--patch',type=int,default=64);a=p.parse_args()
    source=nib.load(a.image)
    if len(source.shape)!=3 or source.header.get_xyzt_units()[0]!='mm' or not(int(source.header['sform_code']) or int(source.header['qform_code'])):
        raise ValueError('Explicit 3D physical TOF grid required')
    image=np.asarray(source.dataobj,dtype=np.float32)
    low,high=np.percentile(image[::7,::7,::3],[.5,99.5])
    if high<=low or not np.isfinite(image).all():raise ValueError('Invalid intensity input')
    image=np.clip((image-low)/(high-low),0,1)
    model,state=load_model(a.checkpoint)
    result=predict_image(model,image,a.patch,progress=lambda n,total:print('Tiles',n,total,flush=True))
    report=export_prediction(result,source.affine,state['classmap'],a.output)
    save_json(a.output/'report.json',report)

if __name__=='__main__':main()

"""One-factor RAS position channels, derived solely from the input image grid."""
import numpy as np
import torch
from torch import nn
from mra.models.outcome_unet import OutcomeUNet
from mra.geometry.space import checked_affine


def ras_channels(shape, patch_affine, full_shape, full_affine, valid=None):
    shape=tuple(shape);full_shape=np.asarray(full_shape,dtype=float)
    if len(shape)!=3 or np.any(np.asarray(shape)<=0) or full_shape.shape!=(3,) or np.any(full_shape<=0):
        raise ValueError('Positive three-dimensional grids required')
    patch_affine=checked_affine(patch_affine);full_affine=checked_affine(full_affine)
    midpoint=(full_shape-1)/2
    center=full_affine[:3,:3]@midpoint+full_affine[:3,3]
    half_extent=np.maximum(np.abs(full_affine[:3,:3])@midpoint,1e-6)
    i=np.arange(shape[0],dtype=float)[:,None,None]
    j=np.arange(shape[1],dtype=float)[None,:,None]
    k=np.arange(shape[2],dtype=float)[None,None,:]
    result=np.empty((3,*shape),dtype=np.float32)
    for axis in range(3):
        a=patch_affine[axis]
        result[axis]=(a[0]*i+a[1]*j+a[2]*k+a[3]-center[axis])/half_extent[axis]
    if valid is not None:
        valid=np.asarray(valid,dtype=bool).reshape(shape);result[:,~valid]=0
    return result


class PositionUNet(OutcomeUNet):
    position_channels=True

    def __init__(self,num_classes=40,base=16):
        super().__init__(num_classes,base)
        previous=self.e0.layers[0]
        # Preserve all baseline initial weights and random state; only add zero coordinate kernels.
        with torch.random.fork_rng(devices=[]):
            expanded=nn.Conv3d(4,base,3,padding=1,bias=False)
        with torch.no_grad():
            expanded.weight.zero_();expanded.weight[:,:1].copy_(previous.weight)
        self.e0.layers[0]=expanded


def build_model(config):
    config=dict(config);variant=config.pop('variant','image-only')
    if variant=='image-only':return OutcomeUNet(**config)
    if variant=='ras-position':return PositionUNet(**config)
    raise ValueError('Unknown model variant')

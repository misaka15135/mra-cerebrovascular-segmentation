"""Native IJK patches with padding validity and explicit world-coordinate provenance."""
from pathlib import Path
import json
import numpy as np
from mra.geometry.space import apply_affine
from mra.data.training_inputs import IGNORE

def crop(array, start, shape, fill=0):
    start=np.asarray(start,dtype=int); shape=np.asarray(shape,dtype=int)
    result=np.full(tuple(shape),fill,dtype=array.dtype); valid=np.zeros(tuple(shape),dtype=bool)
    lo=np.maximum(start,0); hi=np.minimum(start+shape,array.shape)
    if np.all(hi>lo):
        src=tuple(slice(int(a),int(b)) for a,b in zip(lo,hi))
        dst=tuple(slice(int(a),int(b)) for a,b in zip(lo-start,hi-start))
        result[dst]=array[src];valid[dst]=True
    return result,valid

class CasePatches:
    def __init__(self,cache,shape=(64,64,64)):
        cache=Path(cache); self.shape=tuple(shape)
        self.meta=json.loads((cache/'cache.json').read_text(encoding='utf-8'))
        self.arrays={n:np.load(cache/(n+'.npy'),mmap_mode='r') for n in ('image','mask','semantic','named','unnamed')}

    def sample(self,rng,kind=None):
        kind=kind or rng.choice(['named','unnamed','random'],p=[0.5,0.25,0.25])
        pool=self.arrays.get(kind)
        if kind!='random' and len(pool):
            center=pool[rng.integers(len(pool))]
        else:
            center=np.array([rng.integers(n) for n in self.arrays['image'].shape]);kind='random'
        start=np.asarray(center)-np.array(self.shape)//2
        image,valid=crop(self.arrays['image'],start,self.shape)
        mask,_=crop(self.arrays['mask'],start,self.shape)
        semantic,_=crop(self.arrays['semantic'],start,self.shape,IGNORE)
        affine=np.array(self.meta['grid']['ijk_to_world_ras_mm'],dtype=float)
        patch_affine=affine.copy();patch_affine[:3,3]=apply_affine(affine,start)
        return {'image':image[None], 'mask':mask[None].astype(np.float32),
                'semantic':semantic.astype(np.int64),'valid':valid[None],
                'start_ijk':start.tolist(),'affine_ras_mm':patch_affine.tolist(),
                'sampling_kind':kind,'case_id':self.meta['contract']['row']['case_id'],
                'constraint_group':self.meta['contract']['row']['constraint_group']}

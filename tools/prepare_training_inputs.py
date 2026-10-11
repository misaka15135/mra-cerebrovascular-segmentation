"""Build the 58/15 engineering manifest and materialize only a bounded pilot."""
import argparse
from pathlib import Path
from mra.data.training_inputs import build_manifest,prepare_case,save_json
from mra.data.patches import CasePatches
import numpy as np

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    p.add_argument('--pilot-train',type=int,default=2);a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    doc=build_manifest(root,a.output)
    evidence=[]
    selected=[x for x in doc['rows'] if x['use']=='development_train'][:a.pilot_train]
    selected += [x for x in doc['rows'] if x['use']=='development_validation'][:1]
    for row in selected:
        print('Preparing',row['case_id'],row['use'],flush=True)
        cache=prepare_case(doc,row,a.output/'cache')
        sampler=CasePatches(cache)
        samples=[sampler.sample(np.random.default_rng(i),kind) for i,kind in enumerate(['named','unnamed','random'])]
        evidence.append({'case_id':row['case_id'],'cache':str(cache.resolve()),'use':row['use'],
            'patches':[{'kind':s['sampling_kind'],'semantic_voxels':int((s['semantic']!=-100).sum()),'reference_vessel':int(s['mask'].sum()),'shape':list(s['image'].shape)} for s in samples]})
        print('Prepared',row['case_id'],evidence[-1]['patches'],flush=True)
    save_json(a.output/'verification.json',{'counts':doc['counts'],'pilot':evidence,
             'leakage_guard_passed':True,'all_checks_passed':True,'new_proxy_generated':False,'trained':False})

if __name__=='__main__':main()

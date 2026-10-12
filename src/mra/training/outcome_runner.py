"""Bounded actual training with explicit source release, GPU claim and resumable state."""
from __future__ import annotations
import argparse
from pathlib import Path
import json
import os
import time
import platform
import subprocess
import shutil
from collections import OrderedDict
from datetime import datetime,timezone
import numpy as np
import torch
from mra.data.training_inputs import load_manifest,prepare_case,verified
from mra.training.atomic_io import save_json,replace_file
from mra.data.labels import sha_file
from mra.data.patches import CasePatches
from mra.models.refinement_v2.position_model import build_model,ras_channels
from mra.training.outcome_losses import multitask_loss
from mra.inference.outcome_predict import predict_image,export_prediction
from mra.evaluation.outcome_metrics import curve_naming,binary_metrics,proxy_metrics,case_mean
from mra.geometry.space import Grid
from mra.data.extract import SceneBundle
from mra.data.labels import LabelSchema

def utc():return datetime.now(timezone.utc).isoformat()

def evaluate_case(result,row,cache,root,cmap):
    """Evaluate completed image-only inference; reference is read afterwards."""
    predicted_mask=result['vessel_probability']>=.5
    legacy=np.asarray([x['legacy_id'] for x in cmap['classes']],dtype=np.uint16)[result['semantic_index']]
    legacy[~predicted_mask]=0
    grid=Grid(tuple(row['image_grid']['shape']),np.asarray(row['image_grid']['ijk_to_world_ras_mm']))
    paired=np.load(verified(root,row['paired_centerlines']))
    schema=LabelSchema.load(root/'configs/labels/legacy41_v1.json')
    with SceneBundle(root/row['source_path']) as bundle:
        points=json.loads(bundle.zip.read(row['markup_member']))['markups'][0]['controlPoints']
    if len(points)!=len(paired['offsets'])-1:raise ValueError('Curve/markup version mismatch')
    excluded={x['curve_index'] for x in row['curve_exclusions'] if not x['retained']}
    curves=[]
    for index,cp in enumerate(points):
        label=schema.classify(cp.get('label'))
        if index in excluded or label.state!='supported':continue
        a,b=paired['offsets'][index:index+2]
        curve=paired['points_ras_mm'][paired['connectivity'][a:b]]
        curves.append((curve,label.legacy_id))
    naming=curve_naming(legacy,grid,curves)
    reference_mask=np.load(cache/'mask.npy',mmap_mode='r')
    reference_semantic=np.load(cache/'semantic.npy',mmap_mode='r')
    totals={'tp':0,'fp':0,'fn':0};rows=[{'train_index':i,'support':0,'tp':0,'fp':0,'fn':0} for i in range(len(cmap['classes']))]
    correct=covered=0
    for i in range(0,predicted_mask.shape[0],64):
        block=slice(i,i+64)
        bm=binary_metrics(predicted_mask[block],reference_mask[block])
        for key in totals:totals[key]+=bm[key]
        r=reference_semantic[block];v=r>=0
        p=result['semantic_index'][block][v].copy();p[~predicted_mask[block][v]]=-100
        pm=proxy_metrics(p,r[v],len(rows));covered+=pm['covered_voxels'];correct+=int((p==r[v]).sum())
        for target,source in zip(rows,pm['per_class']):
            for key in ('support','tp','fp','fn'):target[key]+=source[key]
    for r in rows:r['dice']=2*r['tp']/(2*r['tp']+r['fp']+r['fn']) if r['support'] else None
    tp,fp,fn=totals['tp'],totals['fp'],totals['fn'];support=[r['dice'] for r in rows if r['support']]
    return {'case_id':row['case_id'],'constraint_group':row['constraint_group'],**naming,
        'binary':{**totals,'dice':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,'recall':tp/(tp+fn) if tp+fn else None},
        'proxy':{'covered_voxels':covered,'accuracy':correct/covered if covered else None,
                 'macro_dice_supported':float(np.mean(support)) if support else None,'per_class':rows},
        'retained_reference_curves':len(curves),'excluded_curves':len(excluded),
        'patient_independence_verified':False,'dense_expert_accuracy':None}

def evaluate_model(model,doc,cache_root,output,patch=64,deadline=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    root=Path(doc['root']);cmap=json.loads(verified(root,doc['classmap']).read_text(encoding='utf-8'))
    cases=[];model.eval();selected=[x for x in doc['rows'] if x['use']=='development_validation']
    started=time.monotonic()
    for row in selected:
        if deadline and time.monotonic()>=deadline:break
        cache=prepare_case(doc,row,cache_root)
        image=np.load(cache/'image.npy',mmap_mode='r')
        print('Validation image-only inference',row['case_id'],flush=True)
        def progress(n,total):
            if deadline and time.monotonic()>=deadline:raise TimeoutError('Validation budget reached')
        try:result=predict_image(model,image,patch,progress=progress,affine=row['image_grid']['ijk_to_world_ras_mm'])
        except TimeoutError:break
        metrics=evaluate_case(result,row,cache,root,cmap)
        physical=export_prediction(result,row['image_grid']['ijk_to_world_ras_mm'],cmap,output/row['case_id'])
        metrics['prediction']=str(output/row['case_id']);metrics['physical_export']=physical
        cases.append(metrics);save_json(output/'case_metrics.json',cases)
        print('Validation case',json.dumps({'case_id':row['case_id'],'top1':metrics['top1'],'binary_dice':metrics['binary']['dice']}),flush=True)
        del result,image
    case_equal=case_mean(cases)
    summary={'cases':cases,**case_equal,'complete':len(cases)==len(selected),'expected_cases':len(selected),
        'elapsed_seconds':time.monotonic()-started,'patient_independence_verified':False,
        'reference':'stored curves / coverage proxy / stored binary mask, unreviewed',
        'dense_expert_accuracy':None,'accuracy_improvement':None}
    save_json(output/'summary.json',summary);return summary

def train(args):
    root=Path(__file__).resolve().parents[3]
    owner=json.loads((root/f'work_orders/.claims/{args.ticket}/owner.json').read_text(encoding='utf-8'))
    if owner['owner']!=args.owner:raise ValueError('GPU ticket owner mismatch')
    protocol=json.loads(args.protocol.read_text(encoding='utf-8'))
    if not protocol['training_authorized'] or not protocol['feasibility_only']:raise ValueError('Missing engineering release')
    if sha_file(args.manifest)!=protocol['manifest']['sha256']:raise ValueError('Manifest differs from release')
    doc=load_manifest(args.manifest);cmap=json.loads(verified(root,doc['classmap']).read_text(encoding='utf-8'))
    if doc['classmap']!=protocol['classmap']:raise ValueError('Class map differs from release')
    rows=[x for x in doc['rows'] if x['use']=='development_train'][:args.cases]
    if not rows:raise ValueError('No training cases')
    if args.steps<=0 or args.max_seconds<=0 or args.patch<8 or args.patch%4:
        raise ValueError('Positive budget and patch divisible by four required')
    if not torch.cuda.is_available():raise RuntimeError('CUDA not available; do not silently fall back')
    args.output.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(4);torch.manual_seed(args.seed);torch.cuda.manual_seed_all(args.seed)
    np.random.seed(args.seed);rng=np.random.default_rng(args.seed)
    torch.backends.cudnn.benchmark=False
    torch.use_deterministic_algorithms(True,warn_only=True)
    model_config={'num_classes':len(cmap['classes']),'base':16}
    if args.variant!='image-only':model_config['variant']=args.variant
    model=build_model(model_config).cuda();optimizer=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=1e-4)
    scaler=torch.cuda.amp.GradScaler();torch.cuda.reset_peak_memory_stats()
    initial_step=0;best_metric=None;bad_evaluations=0
    if args.resume:
        previous=torch.load(args.resume,map_location='cuda')
        if previous['manifest_sha256']!=sha_file(args.manifest) or previous['protocol_sha256']!=sha_file(args.protocol):
            raise ValueError('Resume belongs to another data/protocol contract')
        if previous['model_config']!=model_config or previous['seed']!=args.seed or previous['mode']!=args.mode:
            raise ValueError('Resume model/seed/mode differs')
        model.load_state_dict(previous['model']);optimizer.load_state_dict(previous['optimizer']);scaler.load_state_dict(previous['scaler'])
        initial_step=previous['step'];rng.bit_generator.state=previous['numpy_rng']
        torch.set_rng_state(previous['torch_rng'].cpu());torch.cuda.set_rng_state_all([x.cpu() for x in previous['cuda_rng']])
        best_metric=previous.get('best_validation_top1');bad_evaluations=previous.get('bad_evaluations',0)
    git=subprocess.run(['git','-c',f'safe.directory={root.as_posix()}','rev-parse','HEAD'],cwd=root,capture_output=True,text=True).stdout.strip()
    run={'schema_version':1,'created_utc':utc(),'worker_pid':os.getpid(),'ticket':args.ticket,'owner':args.owner,
        'arguments':vars(args).copy(),'seed':args.seed,'model_config':model_config,'git_commit':git,
        'manifest_sha256':sha_file(args.manifest),'protocol_sha256':sha_file(args.protocol),
        'classmap_sha256':doc['classmap']['sha256'],'software':{'python':platform.python_version(),'torch':torch.__version__,'cuda':torch.version.cuda,'numpy':np.__version__},
        'gpu':torch.cuda.get_device_name(),'training_cases':[{'case_id':x['case_id'],'constraint_group':x['constraint_group']} for x in rows],
        'mode':args.mode,'patient_independence_verified':False,'accuracy_claim':'none; fixed-patch pilot is not validation',
        'code_hashes':{str(Path(f).relative_to(root)):sha_file(Path(f)) for f in [__file__,root/'src/mra/training/atomic_io.py',root/'src/mra/models/outcome_unet.py',root/'src/mra/models/refinement_v2/position_model.py',root/'src/mra/training/outcome_losses.py',root/'src/mra/data/training_inputs.py',root/'src/mra/data/patches.py',root/'src/mra/evaluation/outcome_metrics.py',root/'src/mra/inference/outcome_predict.py']}}
    run['arguments']={k:str(v) if isinstance(v,Path) else v for k,v in run['arguments'].items()}
    save_json(args.output/'run_manifest.json',run)
    snapshot=args.output/'source_snapshot';snapshot.mkdir()
    for filename,digest in run['code_hashes'].items():
        target=snapshot/Path(filename).name;shutil.copy2(root/filename,target)
        if sha_file(target)!=digest:raise ValueError('Source changed while starting run')
    start=time.monotonic();records=[];samplers=OrderedDict();fixed=[];step=initial_step;skipped=0
    row_by_case={row['case_id']:row for row in rows}
    def release_oldest_sampler():
        _,old=samplers.popitem(last=False)
        # Patches own copied arrays, so closing the source mapping cannot invalidate a batch.
        for array in old.arrays.values():
            mapping=getattr(array,'_mmap',None)
            if mapping is not None:mapping.close()
        old.arrays.clear()
    def sampler(row):
        key=row['case_id']
        if key not in samplers:
            while len(samplers)>=2:release_oldest_sampler()
            print('Caching training case',key,flush=True)
            directory=prepare_case(doc,row,args.cache)
            samplers[key]=CasePatches(directory,(args.patch,)*3)
        samplers.move_to_end(key)
        return samplers[key]
    if args.mode=='pilot':
        setup_rng=np.random.default_rng(args.seed)
        for row in rows:
            s=sampler(row)
            fixed += [s.sample(setup_rng,k) for k in ('named','named','unnamed','random')]
        save_json(args.output/'pilot_patches.json',[{k:v for k,v in x.items() if k not in {'image','mask','semantic','valid'}} for x in fixed])
    def checkpoint(name):
        path=args.output/name;temp=path.with_suffix('.tmp')
        torch.save({'model':model.state_dict(),'optimizer':optimizer.state_dict(),'scaler':scaler.state_dict(),
            'step':step,'seed':args.seed,'model_config':model_config,'classmap':cmap,
            'numpy_rng':rng.bit_generator.state,'torch_rng':torch.get_rng_state(),'cuda_rng':torch.cuda.get_rng_state_all(),
            'manifest_sha256':run['manifest_sha256'],'protocol_sha256':run['protocol_sha256'],'mode':args.mode,
            'best_validation_top1':best_metric,'bad_evaluations':bad_evaluations},temp)
        replace_file(temp,path);return sha_file(path)
    with (args.output/'metrics.jsonl').open('a',encoding='utf-8',buffering=1) as log:
        try:
            for candidate_step in range(initial_step+1,initial_step+args.steps+1):
                if time.monotonic()-start>args.max_seconds:break
                step=candidate_step
                sample=fixed[(step-1)%len(fixed)] if fixed else sampler(rows[((step-1)//args.patches_per_case)%len(rows)]).sample(rng)
                channels=sample['image']
                if getattr(model,'position_channels',False):
                    grid=row_by_case[sample['case_id']]['image_grid']
                    coords=ras_channels(channels.shape[1:],sample['affine_ras_mm'],grid['shape'],grid['ijk_to_world_ras_mm'],sample['valid'])
                    channels=np.concatenate((channels,coords),axis=0)
                image=torch.from_numpy(channels[None]).cuda()
                mask=torch.from_numpy(sample['mask'][None]).cuda()
                semantic=torch.from_numpy(sample['semantic'][None]).cuda()
                valid=torch.from_numpy(sample['valid'][None]).cuda()
                model.train();optimizer.zero_grad(set_to_none=True)
                with torch.autocast(device_type='cuda'):
                    output=model(image);loss,metrics=multitask_loss(output,mask,semantic,valid)
                if loss is None:skipped+=1;continue
                if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
                scaler.scale(loss).backward();scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(),12.)
                scaler.step(optimizer);scaler.update()
                value={'step':step,'time_utc':utc(),'elapsed_seconds':time.monotonic()-start,
                    'case_id':sample['case_id'],'sampling_kind':sample['sampling_kind'],'loss':float(loss.detach()),**metrics,
                    'peak_cuda_allocated_gib':torch.cuda.max_memory_allocated()/1024**3}
                log.write(json.dumps(value)+'\n');records.append(value)
                if step==1 or step%20==0:print(json.dumps(value),flush=True)
                if value['peak_cuda_allocated_gib']>6:raise RuntimeError('GPU allocation exceeded 6GiB target')
                if step%100==0:checkpoint('latest.pt')
                save_json(args.output/'runtime.json',{'worker_pid':os.getpid(),'state':'running','last_step':step,'log':str(args.output/'metrics.jsonl'),'checkpoint':str(args.output/'latest.pt'),'budget_seconds':args.max_seconds})
                if args.mode=='train' and args.validation_interval and step%args.validation_interval==0:
                    checkpoint('latest.pt')
                    while samplers:release_oldest_sampler()
                    validation=evaluate_model(model,doc,args.cache,args.output/f'validation-step-{step}',args.patch,start+args.max_seconds)
                    score=validation['case_equal_mean']
                    if validation['complete'] and score is not None:
                        if best_metric is None or score>best_metric:
                            best_metric=score;bad_evaluations=0;checkpoint('best.pt')
                        else:bad_evaluations+=1
                        save_json(args.output/'model_selection.json',{'criterion':'complete 15-case mean mm-weighted curve naming Top1; earlier epoch wins tie','best_top1':best_metric,'last_step':step,'bad_evaluations':bad_evaluations})
                    if bad_evaluations>=10:break
            digest=checkpoint('latest.pt')
            summary={'state':'completed_budgeted_run','steps':len(records),'last_step':step,'skipped_all_empty_batches':skipped,
                'elapsed_seconds':time.monotonic()-start,'first_loss':records[0]['loss'] if records else None,
                'last_loss':records[-1]['loss'] if records else None,'peak_cuda_allocated_gib':torch.cuda.max_memory_allocated()/1024**3,
                'checkpoint':str(args.output/'latest.pt'),'checkpoint_sha256':digest,'mode':args.mode,
                'training_cases':len(rows),'clinical_accuracy':None,'accuracy_improvement':None}
            summary['best_validation_top1']=best_metric
            save_json(args.output/'summary.json',summary);save_json(args.output/'runtime.json',{'worker_pid':os.getpid(),**summary})
            print('TRAINING COMPLETE',json.dumps(summary),flush=True)
        except BaseException as error:
            digest=checkpoint('interrupted.pt')
            save_json(args.output/'runtime.json',{'worker_pid':os.getpid(),'state':'failed_or_interrupted','last_step':step,'error':repr(error),'checkpoint_sha256':digest})
            raise

def main():
    p=argparse.ArgumentParser()
    for name in ('manifest','protocol','cache','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--ticket',default='WO-022');p.add_argument('--owner',required=True)
    p.add_argument('--mode',choices=['pilot','train'],default='pilot');p.add_argument('--cases',type=int,default=2)
    p.add_argument('--steps',type=int,default=200);p.add_argument('--max-seconds',type=int,default=1200)
    p.add_argument('--patch',type=int,default=64);p.add_argument('--patches-per-case',type=int,default=64)
    p.add_argument('--seed',type=int,default=20261011);p.add_argument('--lr',type=float,default=1e-3)
    p.add_argument('--resume',type=Path)
    p.add_argument('--variant',choices=['image-only','ras-position'],default='image-only')
    p.add_argument('--validation-interval',type=int,default=0)
    train(p.parse_args())

if __name__=='__main__':main()

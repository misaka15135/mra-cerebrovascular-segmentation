"""Audit completed development inference; never rerun or tune the selected model."""
import argparse
import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import nibabel as nib
import torch
from mra.data.training_inputs import load_manifest, verified
from mra.training.atomic_io import save_json
from mra.data.labels import LabelSchema, sha_file
from mra.data.extract import SceneBundle
from mra.geometry.space import Grid, sample_nearest
from mra.evaluation.outcome_metrics import curve_midpoints


def summarize_matrix(matrix, ids, names):
    """Rows: reference classes; columns: same classes, missed/background, unknown."""
    n=len(ids); total=float(matrix.sum()); correct=float(np.trace(matrix[:,:n]))
    lookup={name:i for i,name in enumerate(names)}
    flips=sum(float(matrix[i,lookup[('R' if name[0]=='L' else 'L')+name[1:]]])
              for i,name in enumerate(names) if name.startswith(('L','R'))
              and ('R' if name[0]=='L' else 'L')+name[1:] in lookup)
    missed=float(matrix[:,n].sum());unknown=float(matrix[:,n+1].sum())
    return {'reference_length_mm':total,'correct_length_mm':correct,
            'missed_length_mm':missed,'unknown_length_mm':unknown,
            'wrong_named_length_mm':total-correct-missed-unknown,
            'contralateral_same_name_length_mm':flips,
            'top1':correct/total if total else None,
            'missed_fraction':missed/total if total else None,
            'unknown_fraction':unknown/total if total else None,
            'contralateral_same_name_fraction':flips/total if total else None,
            'top1_given_named_prediction':correct/(total-missed-unknown) if total>missed+unknown else None}


def main():
    parser=argparse.ArgumentParser()
    for key in ('manifest','run','output'):parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--owner',required=True);parser.add_argument('--max-seconds',type=int,default=900)
    parser.add_argument('--ticket',default='WO-023')
    parser.add_argument('--selection-contract',type=Path)
    args=parser.parse_args();start=time.monotonic();root=Path(__file__).resolve().parents[1]
    owner=json.loads((root/f'work_orders/.claims/{args.ticket}/owner.json').read_text(encoding='utf-8'))
    if owner['owner']!=args.owner:raise ValueError('Analysis owner differs from ticket claim')
    args.output.mkdir(parents=True,exist_ok=False)
    runtime=lambda state,**kw:save_json(args.output/'runtime.json',{'state':state,'worker_pid':os.getpid(),**kw})
    runtime('running',completed_cases=0)
    try:
        doc=load_manifest(args.manifest)
        run_manifest=json.loads((args.run/'run_manifest.json').read_text(encoding='utf-8'))
        if sha_file(args.manifest)!=run_manifest['manifest_sha256']:raise ValueError('Training manifest changed')
        cmap=json.loads(verified(root,doc['classmap']).read_text(encoding='utf-8'))
        ids=[r['legacy_id'] for r in cmap['classes']];names=[r['name'] for r in cmap['classes']]
        index={legacy:i for i,legacy in enumerate(ids)};n=len(ids)
        validations=[]
        for path in args.run.glob('validation-step-*/summary.json'):
            summary=json.loads(path.read_text(encoding='utf-8'))
            validations.append((int(path.parent.name.split('-')[-1]),path,summary))
        complete=[r for r in sorted(validations) if r[2]['complete'] and r[2]['case_equal_mean'] is not None]
        if not complete:raise ValueError('No complete validation')
        step,summary_path,selected=max(complete,key=lambda r:(r[2]['case_equal_mean'],-r[0]))
        state=torch.load(args.run/'best.pt',map_location='cpu')
        if args.selection_contract:
            contract=json.loads(args.selection_contract.read_text(encoding='utf-8'))
            if contract['checkpoint_sha256']!=sha_file(args.run/'best.pt') or contract['selected_step']!=step:
                raise ValueError('External selection checkpoint binding differs')
            if not np.isclose(contract['selected_top1'],selected['case_equal_mean']):
                raise ValueError('External selection score differs')
            selected_score=contract['selected_top1']
        else:selected_score=state['best_validation_top1']
        if state['step']!=step or not np.isclose(selected_score,selected['case_equal_mean']):
            raise ValueError('Best checkpoint does not match declared selection')
        expected={r['case_id']:r for r in doc['rows'] if r['use']=='development_validation'}
        if len(expected)!=15 or {r['case_id'] for r in selected['cases']}!=set(expected):
            raise ValueError('Validation set incomplete or different')
        schema=LabelSchema.load(root/'configs/labels/legacy41_v1.json')
        matrix=np.zeros((n,n+2));cases=[];curves=[];prediction_hashes=[]
        for metrics in selected['cases']:
            if time.monotonic()-start>args.max_seconds:raise TimeoutError('Analysis budget exhausted')
            row=expected[metrics['case_id']];prediction=Path(metrics['prediction'])/'labels.nii.gz'
            image=nib.load(prediction);affine=np.asarray(row['image_grid']['ijk_to_world_ras_mm'])
            if image.shape!=tuple(row['image_grid']['shape']) or not np.allclose(image.affine,affine,atol=1e-5,rtol=0):
                raise ValueError('Prediction grid differs from original input')
            if image.header.get_xyzt_units()[0]!='mm':raise ValueError('Prediction units not mm')
            volume=np.asarray(image.dataobj);grid=Grid(image.shape,affine)
            paired=np.load(verified(root,row['paired_centerlines']))
            with SceneBundle(root/row['source_path']) as bundle:
                points=json.loads(bundle.zip.read(row['markup_member']))['markups'][0]['controlPoints']
            if len(points)!=len(paired['offsets'])-1:raise ValueError('Markup/curve version mismatch')
            excluded={r['curve_index'] for r in row['curve_exclusions'] if not r['retained']}
            case_matrix=np.zeros_like(matrix);outside_mm=0.
            for curve_index,cp in enumerate(points):
                label=schema.classify(cp.get('label'))
                if curve_index in excluded or label.state!='supported':continue
                a,b=paired['offsets'][curve_index:curve_index+2]
                curve=paired['points_ras_mm'][paired['connectivity'][a:b]]
                xyz,weights=curve_midpoints(curve,.3);pred,valid=sample_nearest(volume,grid,xyz)
                pred[~valid]=0;outside_mm+=float(weights[~valid].sum())
                columns=np.full(len(pred),n+1,dtype=int);columns[pred==0]=n
                for legacy,column in index.items():columns[pred==legacy]=column
                if not np.isin(pred,ids+[0,65535]).all():raise ValueError('Unexpected exported class')
                curve_matrix=np.zeros_like(matrix)
                np.add.at(curve_matrix[index[label.legacy_id]],columns,weights)
                case_matrix+=curve_matrix
                curves.append({'case_id':row['case_id'],'curve_index':curve_index,'reference_name':label.normalized,
                               **summarize_matrix(curve_matrix,ids,names)})
            observed=summarize_matrix(case_matrix,ids,names)
            if not np.isclose(observed['top1'],metrics['top1'],atol=1e-8,rtol=0):
                raise ValueError('Native exported-label Top1 disagrees with training evaluator')
            matrix+=case_matrix
            binary=metrics['binary'];reference_voxels=binary['tp']+binary['fn']
            cases.append({'case_id':row['case_id'],'constraint_group':row['constraint_group'],**observed,
                          'outside_reference_length_mm':outside_mm,'binary':binary,
                          'proxy_covered_fraction_of_reference_mask':metrics['proxy']['covered_voxels']/reference_voxels if reference_voxels else None,
                          'proxy':metrics['proxy'],'export':metrics['physical_export'],'prediction':str(prediction),
                          'excluded_curves':metrics['excluded_curves']})
            prediction_hashes.append({'case_id':row['case_id'],'path':str(prediction),'sha256':sha_file(prediction)})
            paired.close();del volume,image
            runtime('running',completed_cases=len(cases));print('Analyzed',row['case_id'],len(cases),flush=True)
        class_rows=[]
        for i,name in enumerate(names):
            support=float(matrix[i].sum());predicted=float(matrix[:,i].sum());tp=float(matrix[i,i])
            order=np.argsort(matrix[i])[::-1]
            confusions=[{'prediction':(names+["MISSED/BACKGROUND","UNKNOWN"])[j],'length_mm':float(matrix[i,j])}
                        for j in order if j!=i and matrix[i,j]>0][:5]
            class_rows.append({'legacy_id':ids[i],'name':name,'reference_length_mm':support,'correct_length_mm':tp,
                               'top1':tp/support if support else None,
                               'length_dice':2*tp/(support+predicted) if support else None,
                               'confusions':confusions})
        per_case_mean=float(np.mean([r['top1'] for r in cases]))
        if not np.isclose(per_case_mean,selected['case_equal_mean'],atol=1e-8,rtol=0):raise ValueError('Case-mean mismatch')
        distal_names={'LA2','RA2','LM2','RM2','LP2','RP2'}
        distal=matrix[[i for i,name in enumerate(names) if name in distal_names]].sum(axis=0)
        eligible=[r for r in class_rows if r['reference_length_mm']>0]
        result={'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),'selected_step':step,
                'selection':'complete 15-case equal mean physical-length Top1; earlier wins tie',
                'case_equal_top1':per_case_mean,'pooled_curve':summarize_matrix(matrix,ids,names),
                'case_equal_binary_dice':float(np.mean([r['binary']['dice'] for r in cases])),
                'case_equal_binary_recall':float(np.mean([r['binary']['recall'] for r in cases])),
                'eligible_classes':len(eligible),'class_macro_curve_top1':float(np.mean([r['top1'] for r in eligible])),
                'distal_named_group':{'names':sorted(distal_names),'reference_length_mm':float(distal.sum()),
                    'missed_fraction':float(distal[n]/distal.sum()) if distal.sum() else None,
                    'lumen_calibre_measured':False,'note':'Distal names are not measured small-calibre truth'},
                'cases':cases,'classes':class_rows,
                'validations':[{'step':s,'complete':m['complete'],'case_equal_top1':m['case_equal_mean'],
                               'case_equal_binary_dice':float(np.mean([c['binary']['dice'] for c in m['cases']])),
                               'seconds':m['elapsed_seconds']} for s,p,m in sorted(validations)],
                'weights':{'path':str(args.run/'best.pt'),'sha256':sha_file(args.run/'best.pt')},
                'latest_weights':{'path':str(args.run/'latest.pt'),'sha256':sha_file(args.run/'latest.pt')},
                'manifest_sha256':sha_file(args.manifest),'protocol_sha256':run_manifest['protocol_sha256'],
                'analysis_source_sha256':sha_file(Path(__file__)),'prediction_hashes':prediction_hashes,
                'software':{'numpy':np.__version__,'nibabel':nib.__version__,'torch':torch.__version__},
                'curve_spacing_mm':.3,'patient_independence_verified':False,'clinical_accuracy':None,'accuracy_improvement':None,
                'limitations':['Development-selected score, not independent test.','Unreviewed curves/proxy/masks, not expert dense truth.',
                              'Semantic rejection threshold zero; zero unknown does not imply certainty.',
                              'No lumen-calibre reference; distal-name subgroup cannot establish fine-vessel causality.',
                              'No confidence-threshold tuning, bootstrap or architecture change performed.']}
        save_json(args.output/'report.json',result)
        save_json(args.output/'curve_errors.json',curves)
        save_json(args.output/'confusion_mm.json',{'reference_names':names,'prediction_names':names+['MISSED/BACKGROUND','UNKNOWN'],'matrix':matrix.tolist()})
        text=['# 首轮模型开发集误差报告','',f'预登记选择第{step}步，15例等权曲线Top1 {per_case_mean:.2%}。',
              f'二值Dice {result["case_equal_binary_dice"]:.2%}、Recall {result["case_equal_binary_recall"]:.2%}。',
              '仅开发结果，参考未专家复核，患者独立性未认证；不能作临床精度或技术提升宣称。','',
              '| 病例 | 曲线Top1 | 曲线漏分 | 对侧同名错误 | 二值Dice |','| --- | --- | --- | --- | --- |']
        text.extend(f'| {r["case_id"]} | {r["top1"]:.2%} | {r["missed_fraction"]:.2%} | {r["contralateral_same_name_fraction"]:.2%} | {r["binary"]["dice"]:.2%} |' for r in cases)
        text+=['','## 各类支持与混淆','', '| 类别 | 参考长度mm | Top1 | 主要错误 |','| --- | --- | --- | --- |']
        text.extend(f'| {r["name"]} | {r["reference_length_mm"]:.1f} | {r["top1"]:.2%} | '+', '.join(x['prediction'] for x in r['confusions'])+' |' if r['top1'] is not None else f'| {r["name"]} | 0 | null | 无参考支持 |' for r in class_rows)
        text+=['','unknown阈值固定为0，unknown=0不等于可靠。细血管管径未实测，仅另列远端命名类别组；因果机制待消融。',
               '全部逐曲线错误、毫米混淆矩阵、预测/权重hash及资源记录见同目录JSON和训练run_manifest/summary。']
        (args.output/'report.md').write_text('\n'.join(text)+'\n',encoding='utf-8')
        runtime('completed',completed_cases=len(cases),selected_step=step,report=str(args.output/'report.json'),
                elapsed_seconds=time.monotonic()-start)
        print('ANALYSIS COMPLETE',json.dumps({'step':step,'top1':per_case_mean}),flush=True)
    except BaseException as error:
        runtime('failed',error=repr(error),elapsed_seconds=time.monotonic()-start);raise


if __name__=='__main__':main()

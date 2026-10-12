"""Finish fixed-checkpoint evaluation only, then audit a paired development ablation."""
import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import torch
from mra.data.labels import sha_file
from mra.data.training_inputs import load_manifest
from mra.training.atomic_io import save_json
from mra.inference.outcome_predict import load_model
from mra.training.outcome_runner import evaluate_model
from mra.evaluation.outcome_metrics import case_mean


def paired_bootstrap(baseline,candidate,repeats=10000,seed=20261012):
    a={r['case_id']:r for r in baseline};b={r['case_id']:r for r in candidate}
    if len(a)!=len(baseline) or len(b)!=len(candidate) or set(a)!=set(b):raise ValueError('Case pairing differs')
    groups={};rows=[]
    for key in sorted(a):
        if a[key]['constraint_group']!=b[key]['constraint_group']:raise ValueError('Constraint pairing differs')
        delta=float(b[key]['top1']-a[key]['top1']);group=a[key]['constraint_group']
        groups.setdefault(group,[]).append(delta)
        rows.append({'case_id':key,'constraint_group':group,'baseline_top1':a[key]['top1'],
                     'candidate_top1':b[key]['top1'],'delta_top1':delta,
                     'baseline_binary_dice':a[key]['binary']['dice'],'candidate_binary_dice':b[key]['binary']['dice']})
    if not rows:raise ValueError('No paired cases')
    values=list(groups.values());sums=np.array([sum(g) for g in values]);counts=np.array([len(g) for g in values])
    if len(groups)>=2:
        draws=np.random.default_rng(seed).integers(len(groups),size=(repeats,len(groups)))
        means=sums[draws].sum(1)/counts[draws].sum(1);ci=[float(x) for x in np.quantile(means,[.025,.975])]
    else:ci=None
    return {'mean_delta_top1':float(np.mean([r['delta_top1'] for r in rows])),
            'bootstrap_95_ci':ci,'repeats':repeats,'seed':seed,'constraint_groups':len(groups),
            'bootstrap_unit':'provisional constraint group; not certified patient',
            'wins':sum(r['delta_top1']>1e-12 for r in rows),'harms':sum(r['delta_top1'] < -1e-12 for r in rows),
            'ties':sum(abs(r['delta_top1'])<=1e-12 for r in rows),'cases':rows,
            'ci_scope':'conditional on selected checkpoints; excludes epoch selection and training-seed uncertainty'}


def complete_window(summaries,steps,case_ids):
    if set(summaries)!=set(steps):raise ValueError('Epoch window differs')
    for step in steps:
        summary=summaries[step]
        if not summary['complete'] or len(summary['cases'])!=len(case_ids) or {r['case_id'] for r in summary['cases']}!=set(case_ids):
            raise ValueError('Incomplete or different evaluation cohort')


def main():
    p=argparse.ArgumentParser()
    for key in ('registration','manifest','cache','baseline-run','candidate-run','output'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--owner',required=True);p.add_argument('--supplement-seconds',type=int,default=1200)
    args=p.parse_args();root=Path(__file__).resolve().parents[1];start=time.monotonic()
    lock=json.loads((root/'work_orders/.claims/WO-024/owner.json').read_text(encoding='utf-8'))
    if lock['owner']!=args.owner:raise ValueError('Owner mismatch')
    args.output.mkdir(parents=True,exist_ok=False)
    runtime=lambda phase,**kw:save_json(args.output/'runtime.json',{'worker_pid':os.getpid(),'phase':phase,**kw})
    runtime('verifying_contracts',state='running')
    try:
        config=json.loads(args.registration.read_text(encoding='utf-8'));doc=load_manifest(args.manifest)
        if sha_file(args.manifest)!=config['manifest_sha256']:raise ValueError('Manifest differs')
        baseline=json.loads(Path(config['baseline_report']).read_text(encoding='utf-8'))
        if sha_file(Path(config['baseline_report']))!=config['baseline_report_sha256']:raise ValueError('Baseline audit differs')
        steps=config['matched_validation_steps'];ids=config['fixed_validation_case_ids']
        summaries=[];bindings=[]
        for run in (args.baseline_run,args.candidate_run):
            manifest=json.loads((run/'run_manifest.json').read_text(encoding='utf-8'))
            if manifest['manifest_sha256']!=config['manifest_sha256'] or manifest['protocol_sha256']!=config['protocol_sha256']:
                raise ValueError('Run belongs to different release')
            if manifest['seed']!=config['seed']:raise ValueError('Different initialization seed')
            values={}
            for step in steps:
                file=run/f'validation-step-{step}'/'summary.json'
                values[step]=json.loads(file.read_text(encoding='utf-8'))
                bindings.append({'path':str(file),'sha256':sha_file(file)})
            summaries.append(values)
        control,candidate=summaries;complete_window(control,steps,ids)
        partial=[step for step in steps if not candidate[step]['complete']]
        supplemental_seconds=0.
        if partial:
            if partial!=[steps[-1]]:raise ValueError('Only final fixed checkpoint may need supplemental inference')
            step=partial[0];old=candidate[step];known={r['case_id'] for r in old['cases']}
            if len(known)!=len(old['cases']) or not known.issubset(ids):raise ValueError('Partial cases differ')
            checkpoint=args.candidate_run/'latest.pt';model,state=load_model(checkpoint)
            if state['step']!=step:raise ValueError('Latest weights differ from partial inference epoch')
            runtime('supplemental_image_only_inference',state='running',checkpoint_step=step,
                    missing_cases=[x for x in ids if x not in known],checkpoint_sha256=sha_file(checkpoint))
            subset=dict(doc);subset['rows']=[r for r in doc['rows'] if r['use']=='development_validation' and r['case_id'] not in known]
            extra=evaluate_model(model,subset,args.cache,args.output/'supplemental_predictions',deadline=time.monotonic()+args.supplement_seconds)
            if not extra['complete']:raise TimeoutError('Supplemental validation still incomplete')
            supplemental_seconds=extra['elapsed_seconds'];lookup={r['case_id']:r for r in old['cases']+extra['cases']}
            cases=[lookup[key] for key in ids]
            merged={**old,'cases':cases,**case_mean(cases),'complete':True,'expected_cases':15,
                    'elapsed_seconds':old['elapsed_seconds']+supplemental_seconds,
                    'supplemental_evaluation_only':True,'checkpoint_sha256':sha_file(checkpoint),
                    'original_partial_summary':str(args.candidate_run/f'validation-step-{step}'/'summary.json')}
            candidate[step]=merged;save_json(args.output/'completed_final_validation.json',merged)
            del model;torch.cuda.empty_cache()
        complete_window(candidate,steps,ids)
        selected=max(steps,key=lambda step:(candidate[step]['case_equal_mean'],-step))
        chosen=args.candidate_run/('latest.pt' if selected==steps[-1] else 'best.pt')
        state=torch.load(chosen,map_location='cpu')
        if state['step']!=selected:raise ValueError('Chosen checkpoint epoch differs')
        view=args.output/'evaluation_view';view.mkdir()
        shutil.copy2(args.candidate_run/'run_manifest.json',view/'run_manifest.json')
        for step in steps:
            folder=view/f'validation-step-{step}';folder.mkdir();save_json(folder/'summary.json',candidate[step])
        shutil.copy2(chosen,view/'best.pt');shutil.copy2(args.candidate_run/'latest.pt',view/'latest.pt')
        selection={'selected_step':selected,'selected_top1':candidate[selected]['case_equal_mean'],
                   'checkpoint_sha256':sha_file(chosen),'original_checkpoint':str(chosen),
                   'stored_checkpoint_old_selection_score':state.get('best_validation_top1'),
                   'source_summaries':bindings,'supplement_seconds':supplemental_seconds}
        save_json(args.output/'selection_contract.json',selection)
        runtime('native_output_error_audit',state='running',selected_step=selected)
        subprocess.run([str(root/'.venv/Scripts/python.exe'),'tools/analyze_outcome.py','--manifest',str(args.manifest),
                        '--run',str(view),'--output',str(args.output/'candidate_audit'),'--owner',args.owner,
                        '--ticket','WO-024','--selection-contract',str(args.output/'selection_contract.json')],cwd=root,check=True)
        audit=json.loads((args.output/'candidate_audit/report.json').read_text(encoding='utf-8'))
        paired=paired_bootstrap(baseline['cases'],audit['cases'])
        eligible=set(config['fixed_eligible_legacy_ids']);by_id={r['legacy_id']:r for r in audit['classes']}
        if any(by_id[i]['top1'] is None for i in eligible):raise ValueError('Fixed eligible support missing')
        base_classes={r['legacy_id']:r for r in baseline['classes']}
        if any(not np.isclose(by_id[i]['reference_length_mm'],base_classes[i]['reference_length_mm'],atol=1e-6,rtol=1e-9) for i in by_id):
            raise ValueError('Reference class denominators differ')
        macro=float(np.mean([by_id[i]['top1'] for i in eligible]));macro_delta=macro-baseline['class_macro_curve_top1']
        gate=paired['mean_delta_top1']>=.01 and macro_delta>=0
        training=json.loads((args.candidate_run/'summary.json').read_text(encoding='utf-8'))
        report={'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),
                'paired_comparison':paired,'baseline_top1':baseline['case_equal_top1'],'candidate_top1':audit['case_equal_top1'],
                'fixed_eligible_legacy_ids':sorted(eligible),'baseline_macro_top1':baseline['class_macro_curve_top1'],
                'candidate_macro_top1':macro,'macro_delta_top1':macro_delta,'development_performance_gate_passed':bool(gate),
                'matched_optimizer_steps':18640,'matched_complete_validation_steps':steps,
                'supplement_evaluation_seconds':supplemental_seconds,'candidate_run_wall_seconds':training['elapsed_seconds'],
                'wall_ceiling_overrun_seconds':max(0.,training['elapsed_seconds']-config['max_seconds']),
                'strict_total_wall_budget_matched':False if partial else training['elapsed_seconds']<=config['max_seconds'],
                'primary_preregistration_all_criteria_met':bool(gate and not partial and training['elapsed_seconds']<=config['max_seconds']),
                'deviation':'Final evaluation supplemented at unchanged18640 weights; no extra training. Optimization/evaluation windows matched, strict registered total-cost claim disallowed.' if partial else None,
                'selected_step':selected,'candidate_selected_checkpoint':selection,
                'candidate_binary_dice':audit['case_equal_binary_dice'],'baseline_binary_dice':baseline['case_equal_binary_dice'],
                'candidate_error_decomposition':audit['pooled_curve'],'baseline_error_decomposition':baseline['pooled_curve'],
                'candidate_audit':str(args.output/'candidate_audit/report.json'),
                'clinical_accuracy':None,'independent_accuracy_improvement':None,
                'limitations':['Single training seed.','Development epoch selection; paired CI excludes selection and seed uncertainty.',
                               'Provisional constraint groups are not certified patients.','Curve/proxy/mask reference unreviewed.',
                               'Unknown=0 with fixed zero rejection threshold does not imply certainty.',
                               'Supplemental evaluation cost reported separately; no strict same-wall efficiency claim.']}
        save_json(args.output/'comparison.json',report)
        lines=['# 位置通道单因素开发集对照','',f'基线Top1 {report["baseline_top1"]:.2%}；候选 {report["candidate_top1"]:.2%}；配对差 {paired["mean_delta_top1"]:.2%}。',
               f'固定37类macro：{report["baseline_macro_top1"]:.2%}→{macro:.2%}。',
               f'病例获益/受损/持平：{paired["wins"]}/{paired["harms"]}/{paired["ties"]}；条件性组bootstrap95%CI {paired["bootstrap_95_ci"]}。',
               ('只匹配优化步数/五个评价窗口，补评成本单列，严格注册总成本对照不成立。' if partial else
                f'优化步数/五个完整评价窗口一致，注册总wall上限为{config["max_seconds"]}s，各自实际耗时另记。')+
               '单seed/开发选择结果不是独立临床精度。','',
               '| 病例 | 基线 | 候选 | 差值 |','| --- | --- | --- | --- |']
        lines.extend(f'| {r["case_id"]} | {r["baseline_top1"]:.2%} | {r["candidate_top1"]:.2%} | {r["delta_top1"]:.2%} |' for r in paired['cases'])
        (args.output/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        runtime('completed',state='completed',selected_step=selected,report=str(args.output/'comparison.json'),elapsed_seconds=time.monotonic()-start)
        print('COMPARISON COMPLETE',json.dumps({'top1':audit['case_equal_top1'],'delta':paired['mean_delta_top1'],'gate':bool(gate)}),flush=True)
    except BaseException as error:
        runtime('failed',state='failed',error=repr(error),elapsed_seconds=time.monotonic()-start);raise


if __name__=='__main__':main()

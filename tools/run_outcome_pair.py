"""One GPU at a time: fresh control and position candidate, then fixed paired audit."""
import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from datetime import datetime,timezone
from mra.data.labels import sha_file
from mra.training.atomic_io import save_json


def training_commands(config,output):
    root=Path(__file__).resolve().parents[1];commands=[]
    for name,variant in [('control','image-only'),('position','ras-position')]:
        command=[str(root/'.venv/Scripts/python.exe'),'tools/train_outcome.py',
                 '--manifest',config['manifest'],'--protocol',config['protocol'],'--cache',config['cache'],
                 '--output',str(Path(output)/name),'--ticket','WO-024','--owner',config['owner'],
                 '--mode','train','--variant',variant,'--cases','58','--seed',str(config['seed']),
                 '--steps',str(config['max_steps']),'--max-seconds',str(config['max_seconds']),
                 '--validation-interval',str(config['validation_interval'])]
        if name=='control' and config.get('control_resume'):
            resume=config['control_resume']
            command[command.index('--steps')+1]=str(config['max_steps']-resume['step'])
            command[command.index('--max-seconds')+1]=str(config['max_seconds']-resume['charged_seconds'])
            command+=['--resume',resume['checkpoint']]
        commands.append((name,command))
    return commands


def verify_run(run,config):
    summary=json.loads((run/'summary.json').read_text(encoding='utf-8'))
    if summary['last_step']!=config['max_steps']:raise ValueError('Fixed optimization window not complete')
    for step in config['matched_validation_steps']:
        result=json.loads((run/f'validation-step-{step}/summary.json').read_text(encoding='utf-8'))
        if not result['complete'] or len(result['cases'])!=15:raise ValueError('Full evaluation window not complete')
    return summary


def control_view(run,output,config):
    """Read-only source history; join resumed control into an explicit evaluation view."""
    prior=Path(config['control_resume']['prior_run']);output.mkdir(parents=True,exist_ok=False)
    summaries={}
    for step in config['matched_validation_steps']:
        source=run/f'validation-step-{step}/summary.json'
        if not source.exists():source=prior/f'validation-step-{step}/summary.json'
        summary=json.loads(source.read_text(encoding='utf-8'))
        folder=output/f'validation-step-{step}';folder.mkdir()
        save_json(folder/'summary.json',summary);summaries[step]=summary
    selected=max(summaries,key=lambda step:(summaries[step]['case_equal_mean'],-step))
    chosen=run/'best.pt'
    if selected<=config['control_resume']['step']:chosen=prior/'best.pt'
    import torch
    if torch.load(chosen,map_location='cpu')['step']!=selected:raise ValueError('Resumed control selection differs')
    for name,source in [('run_manifest.json',run/'run_manifest.json'),('best.pt',chosen),('latest.pt',run/'latest.pt')]:
        shutil.copy2(source,output/name)
    before=(prior/'metrics.jsonl').read_bytes();after=(run/'metrics.jsonl').read_bytes()
    old_last=json.loads(before.splitlines()[-1])['step'];new_first=json.loads(after.splitlines()[0])['step']
    if old_last!=config['control_resume']['step'] or new_first!=old_last+1:raise ValueError('Resume steps overlap or have a gap')
    (output/'metrics.jsonl').write_bytes(before+after)
    summary=json.loads((run/'summary.json').read_text(encoding='utf-8'))
    summary.update(steps=config['max_steps'],elapsed_seconds=summary['elapsed_seconds']+config['control_resume']['charged_seconds'],
                   source_fragments=[str(prior),str(run)],resume_step=config['control_resume']['step'])
    save_json(output/'summary.json',summary)
    return output


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    root=Path(__file__).resolve().parents[1];config=json.loads(args.config.read_text(encoding='utf-8'))
    owner=json.loads((root/'work_orders/.claims/WO-024/owner.json').read_text(encoding='utf-8'))
    if owner['owner']!=config['owner']:raise ValueError('Owner mismatch')
    if sha_file(Path(config['manifest']))!=config['manifest_sha256']:raise ValueError('Manifest changed')
    args.output.mkdir(parents=True,exist_ok=False);start=time.monotonic();history=[]
    write_runtime=lambda phase,**kw:save_json(args.output/'runtime.json',{
        'worker_pid':os.getpid(),'phase':phase,'state':'running','seed':config['seed'],**kw})

    def execute(name,command,child_run=None):
        stdout=args.output/(name+'-stdout.log');stderr=args.output/(name+'-stderr.log')
        print('START',name,flush=True)
        with stdout.open('w',encoding='utf-8') as out,stderr.open('w',encoding='utf-8') as err:
            process=subprocess.Popen(command,cwd=root,stdout=out,stderr=err)
            history.append({'name':name,'launcher_pid':process.pid,'command':command,'stdout':str(stdout),'stderr':str(stderr)})
            save_json(args.output/'process_history.json',history)
            while process.poll() is None:
                observation={}
                if child_run:
                    try:
                        observation=json.loads((child_run/'runtime.json').read_text(encoding='utf-8'))
                    except (OSError,ValueError):pass
                write_runtime(name,child_launcher_pid=process.pid,child_runtime=observation,
                              stdout=str(stdout),stderr=str(stderr),elapsed_seconds=time.monotonic()-start)
                time.sleep(5)
            if process.returncode:raise RuntimeError(f'{name} failed, exit={process.returncode}; inspect {stderr}')
        print('DONE',name,flush=True)

    try:
        commands=training_commands(config,args.output)
        execute(*commands[0],args.output/'control')
        control_reference=args.output/'control'
        if config.get('control_resume'):control_reference=control_view(control_reference,args.output/'control_view',config)
        verify_run(control_reference,config)
        execute('control_audit',[str(root/'.venv/Scripts/python.exe'),'tools/analyze_outcome.py',
                '--manifest',config['manifest'],'--run',str(control_reference),
                '--output',str(args.output/'control_audit'),'--ticket','WO-024','--owner',config['owner']],args.output/'control_audit')
        baseline_file=args.output/'control_audit/report.json'
        baseline=json.loads(baseline_file.read_text(encoding='utf-8'))
        registration=json.loads(Path(config['template_registration']).read_text(encoding='utf-8'))
        registration.update(seed=config['seed'],max_seconds=config['max_seconds'],baseline_report=str(baseline_file),
                            baseline_report_sha256=sha_file(baseline_file),baseline_best_step=baseline['selected_step'],
                            baseline_curve_top1=baseline['case_equal_top1'],baseline_class_macro_top1=baseline['class_macro_curve_top1'],
                            registered_utc=datetime.now(timezone.utc).isoformat(),replication_protocol=str(args.config),
                            comparison_scope='Fresh same-seed paired runs, fixed18640 optimization steps/five full evaluation windows, equal9000s total wall ceilings. Both cache-warm.')
        registration_path=args.output/'replication_registration.json';save_json(registration_path,registration)
        execute(*commands[1],args.output/'position');verify_run(args.output/'position',config)
        a=[json.loads(x) for x in (control_reference/'metrics.jsonl').read_text(encoding='utf-8').splitlines()[:100]]
        b=[json.loads(x) for x in (args.output/'position/metrics.jsonl').read_text(encoding='utf-8').splitlines()[:100]]
        keys=('case_id','sampling_kind','semantic_voxels','valid_voxels')
        if len(a)!=100 or len(b)!=100 or any(tuple(x.get(k) for k in keys)!=tuple(y.get(k) for k in keys) for x,y in zip(a,b)):
            raise ValueError('Paired batch profiles differ')
        execute('comparison',[str(root/'.venv/Scripts/python.exe'),'tools/analyze_outcome_errors.py',
                '--registration',str(registration_path),'--manifest',config['manifest'],'--cache',config['cache'],
                '--baseline-run',str(control_reference),'--candidate-run',str(args.output/'position'),
                '--output',str(args.output/'comparison'),'--owner',config['owner']],args.output/'comparison')
        result=json.loads((args.output/'comparison/comparison.json').read_text(encoding='utf-8'))
        save_json(args.output/'summary.json',{'state':'completed','seed':config['seed'],'first100_batch_profiles_match':True,
                  'comparison':str(args.output/'comparison/comparison.json'),'clinical_accuracy':None,
                  'source_sha256':sha_file(Path(__file__)),'config_sha256':sha_file(args.config),
                  'elapsed_seconds':time.monotonic()-start,'performance_gate_passed':result['development_performance_gate_passed']})
        save_json(args.output/'runtime.json',{'worker_pid':os.getpid(),'state':'completed','phase':'completed',
                  'seed':config['seed'],'report':str(args.output/'comparison/comparison.json'),'elapsed_seconds':time.monotonic()-start})
        print('PAIR COMPLETE',flush=True)
    except BaseException as error:
        save_json(args.output/'runtime.json',{'worker_pid':os.getpid(),'state':'failed','phase':'failed',
                 'error':repr(error),'elapsed_seconds':time.monotonic()-start});raise


if __name__=='__main__':main()

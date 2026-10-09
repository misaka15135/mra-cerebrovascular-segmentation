"""Resumable bounded corpus engineering audit; never infers patient identity or expert truth."""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import time
import traceback

from mra.data.labels import paired_vtk_member, sha_file


def utc(): return datetime.now(timezone.utc).isoformat()


def atomic_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    temp.replace(path)


def select_members(row, policy):
    assets = row['assets']; paths = [a['path'] for a in assets]
    pairs = [{'model': paired_vtk_member(a['path'], paths), 'markup': a['path'],
              'geometry_status': 'pending', 'projection_status': 'pending', 'human_review_status': 'unreviewed'}
             for a in assets if a['role'] == 'semantic_markup_candidate']
    complete = [p for p in pairs if p['model']]
    if not pairs: return None, pairs, 'no_semantic_reference'
    masks = [a['path'] for a in assets if a['role'] == 'vessel_mask_candidate']
    images = [a['path'] for a in assets if a['role'] == 'tof_image_candidate']
    override = False
    if not images:
        images = [p for p in paths if Path(p).name in policy['image_role_override_names']]
        override = bool(images)
    if len(images) != 1 or len(masks) != 1: return None, pairs, 'ambiguous_or_missing_image_mask'
    rank = {name.lower(): i for i, name in enumerate(policy['pair_preference'])}
    preferred = [p for p in complete if Path(p['model']).name.lower() in rank]
    if not preferred: return None, pairs, 'no_registered_primary_pair'
    best_rank = min(rank[Path(p['model']).name.lower()] for p in preferred)
    best = [p for p in preferred if rank[Path(p['model']).name.lower()] == best_rank]
    if len(best) != 1: return None, pairs, 'ambiguous_primary_pair'
    return {'image': images[0], 'mask': masks[0], **{k: best[0][k] for k in ('model','markup')},
            'image_role_override': override, 'selection_rule': policy['policy_version']}, pairs, 'pending'


def build_registry(manifest, policy):
    seen = set(); rows = []
    for source in manifest['rows']:
        path = source['source_path']
        relative = PurePosixPath(path.replace('\\','/'))
        if relative.is_absolute() or '..' in relative.parts or ':' in path:
            raise ValueError('Source path must stay within workspace')
        if path in seen: raise ValueError('Duplicate source path; do not silently multiply cases')
        seen.add(path)
        selected, pairs, status = select_members(source, policy)
        rows.append({'asset_id': hashlib.sha256(path.encode('utf-8')).hexdigest()[:16],
            'source_path': path, 'source_group': source['source_group'], 'case_name': source['case_name'],
            'format': source['format'], 'declared_split': source.get('declared_split'),
            'patient_group': None, 'patient_identity_status': 'unverified', 'split_status': 'not_frozen',
            'filename_group_candidate': source['case_name'], 'source_sha256': source.get('source_sha256'),
            'selected_members': selected, 'versions': pairs, 'status': status,
            'human_review_status': 'unreviewed', 'training_ready': False,
            'attempts': [], 'result': None})
    return {'schema_version': policy.get('schema_version',1), 'policy_version':policy['policy_version'],
        'created_utc': utc(), 'asset_rows': rows,
        'independent_patient_count': None, 'clinical_accuracy': None, 'primary_radius_mm': None, 'training_ready': False}


def summarize(registry):
    return {'asset_rows': len(registry['asset_rows']),
        'named_pair_versions': sum(len(r['versions']) for r in registry['asset_rows']),
        'statuses': dict(Counter(r['status'] for r in registry['asset_rows'])),
        'independent_patient_count': None, 'clinical_accuracy': None,
        'primary_radius_mm': None, 'training_ready': False}


def check_contract(output, files):
    contract = json.loads((output/'run_manifest.json').read_text(encoding='utf-8'))
    if set(files)!=set(contract['input_and_source_hashes']): raise ValueError('Run contract input set changed')
    for name, path in files.items():
        if contract['input_and_source_hashes'].get(name) != sha_file(path):
            raise ValueError(f'Run contract changed: {name}; start a new registry and preserve the old evidence')
        if sha_file(output/'snapshots'/name) != contract['input_and_source_hashes'][name]:
            raise ValueError(f'Run snapshot changed: {name}')
    return contract


def validate_success(directory, projection=False):
    report = json.loads((directory/'report.json').read_text(encoding='utf-8'))
    run = json.loads((directory/'run_manifest.json').read_text(encoding='utf-8'))
    if report.get('clinical_accuracy') is not None: raise ValueError('Engineering output made accuracy claim')
    if projection:
        if report.get('training_ready') or report.get('primary_radius_mm') is not None:
            raise ValueError('Proxy output cannot select a primary radius or declare training ready')
        hashes = run['snapshot_hashes']
    else:
        if report.get('status') != 'passed' or not all(report['checks'].values()):
            raise ValueError('Geometry rejected by strict backend')
        hashes = run['source_hashes']
    if not all(sha_file(directory/name) == h for name,h in hashes.items()):
        raise ValueError('Stage snapshot hash mismatch')
    return report


def verified_proxy_files(directory, report):
    import nibabel as nib
    import numpy as np
    grid = report['grid']; checks = {}
    for row in report['radius_sensitivity']:
        token = str(row['radius_mm']).replace('.','p')
        arrays = {}
        for key in ('target','coverage','conflict'):
            image = nib.load(directory/f'radius_{token}mm_{key}.nii.gz')
            if (list(image.shape) != grid['shape'] or image.header.get_xyzt_units()[0] != 'mm'
                or not np.allclose(image.affine, grid['ijk_to_world_ras_mm'], atol=1e-5, rtol=0)):
                raise ValueError('Proxy NIfTI grid changed')
            arrays[key] = np.asarray(image.dataobj)
        coverage = arrays['coverage'] > 0; conflict = arrays['conflict'] > 0
        ok = (int(coverage.sum()) == row['covered_voxels'] and int(conflict.sum()) == row['conflict_voxels']
            and not np.any(coverage & conflict) and np.all(arrays['target'][~coverage] == -100)
            and np.all(arrays['target'][coverage] > 0) and not np.any(arrays['target'] == 0))
        if not ok: raise ValueError('Proxy target/coverage/conflict payload changed')
        checks[token] = True
    atomic_json(directory/'corpus_verification.json', {'checks': checks, 'clinical_accuracy': None})


def stage(command, directory, policy):
    import psutil
    directory.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy(); env.update(PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1',
        PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='4', MKL_NUM_THREADS='4')
    started = time.monotonic(); peak = 0; reason = None
    with directory.with_suffix('.log').open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env)
        record = {'pid': process.pid, 'command': command, 'started_utc': utc(), 'status': 'running',
            'budget_seconds': policy['stage_timeout_seconds'], 'rss_limit_bytes': policy['rss_limit_bytes']}
        atomic_json(directory.parent/'process.json', record)
        while process.poll() is None:
            try:
                p = psutil.Process(process.pid)
                rss = sum(c.memory_info().rss for c in [p,*p.children(recursive=True)] if c.is_running())
                peak = max(peak,rss)
            except (psutil.NoSuchProcess,psutil.AccessDenied): pass
            if time.monotonic()-started > policy['stage_timeout_seconds']: reason = 'stage_timeout'
            if peak > policy['rss_limit_bytes']: reason = 'stage_rss_budget'
            if reason:
                # Only the child tree created here, never another worker.
                if os.name == 'nt': subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
                else: process.kill()
                process.wait(); break
            time.sleep(.25)
        record.update(status='passed' if process.returncode == 0 else 'failed', returncode=process.returncode,
            stopped_reason=reason, seconds=time.monotonic()-started, peak_rss_bytes=peak)
        atomic_json(directory.parent/'process.json',record)
    return record


def files_for(args):
    root = args.root.resolve()
    result={'manifest': args.manifest.resolve(), 'schema': args.schema.resolve(),
        'policy': args.policy.resolve(), 'projection_policy': args.projection_policy.resolve(),
        'corpus_projection.py': Path(__file__), 'extract.py': root/'src/mra/data/extract.py',
        'space.py': root/'src/mra/geometry/space.py', 'labels.py': root/'src/mra/data/labels.py',
        'projection.py': root/'src/mra/data/projection.py', 'software-lock.txt': root/'environment/requirements-lock.txt'}
    if getattr(args,'grid_policy',None):
        result.update(grid_policy=args.grid_policy.resolve(), **{'grid_proxy.py':root/'src/mra/data/grid_proxy.py'})
    for key in ('prior_registry','reuse_grid_pilot'):
        value=getattr(args,key,None)
        if value: result[key]=value.resolve() if key=='prior_registry' else value.resolve()/'final_review.json'
    contract=args.output/'run_manifest.json'
    if args.mode=='process' and contract.exists():
        for key,path in json.loads(contract.read_text(encoding='utf-8')).get('reference_files',{}).items():
            if key in result and result[key]!=Path(path): raise ValueError('Reference path changed')
            result[key]=Path(path)
    return result


def migrate_history(registry, previous_path, root, pilot=None):
    """Carry evidence into a new version without rewriting old outcomes."""
    previous_path=previous_path.resolve(); previous_root=previous_path.parent
    if (previous_root/'runner.claim').exists(): raise ValueError('Prior registry still locked')
    previous=json.loads(previous_path.read_text(encoding='utf-8'))
    old_run=json.loads((previous_root/'run_manifest.json').read_text(encoding='utf-8'))
    if previous.get('training_ready') or previous.get('clinical_accuracy') is not None:
        raise ValueError('Prior registry has unsupported clinical claims')
    if any(r['status']=='running' for r in previous['asset_rows']): raise ValueError('Prior case still running')
    if not all(sha_file(previous_root/'snapshots'/n)==h for n,h in old_run['input_and_source_hashes'].items()):
        raise ValueError('Prior registry snapshot changed')
    old_rows={r['asset_id']:r for r in previous['asset_rows']}
    if len(old_rows)!=len(previous['asset_rows']) or set(old_rows)!={r['asset_id'] for r in registry['asset_rows']}:
        raise ValueError('Migration asset set differs')
    for row in registry['asset_rows']:
        old=old_rows[row['asset_id']]
        if (old['source_path']!=row['source_path'] or old['patient_group'] is not None
            or {(v['model'],v['markup']) for v in old['versions']}!={(v['model'],v['markup']) for v in row['versions']}):
            raise ValueError('Migration identity/version contract changed')
        if old['selected_members'] and (not row['selected_members'] or any(old['selected_members'][k]!=row['selected_members'][k] for k in ('image','mask','model','markup'))):
            raise ValueError('Migration selected pair changed')
        row['historical_evidence']={'registry_path':str(previous_path),'registry_sha256':sha_file(previous_path),
            'row':old,'interpretation':'historical strict evidence retained; new native-mask engineering audit is separate'}
        if old.get('source_sha256'): row['source_sha256']=old['source_sha256']
        if old['status'] not in ('pending','geometry_requires_review'):
            row['status']=old['status']
        geo=(old.get('result') or {}).get('geometry_report')
        if geo:
            path=(previous_root/geo).resolve()
            if not path.is_relative_to(previous_root): raise ValueError('Historical geometry path escapes run')
            row['cached_geometry']={'directory':str(path.parent),'report_sha256':sha_file(path),
                'manifest_sha256':sha_file(path.parent/'run_manifest.json')}
        if pilot:
            candidate=pilot.resolve()/'cases'/row['asset_id']/'projection'
            if (candidate/'report.json').exists():
                if not row.get('cached_geometry'): raise ValueError('Cached proxy lacks bound geometry')
                row['reuse_proxy']={'directory':str(candidate),'report_sha256':sha_file(candidate/'report.json'),
                    'manifest_sha256':sha_file(candidate/'run_manifest.json')}
        for version in row['versions']:
            prior=next(v for v in old['versions'] if v['model']==version['model'] and v['markup']==version['markup'])
            version['historical_states']={k:prior[k] for k in ('geometry_status','projection_status','human_review_status')}
    registry['migration']={'previous_registry':str(previous_path),'previous_sha256':sha_file(previous_path),
        'old_evidence_unchanged':True,'reused_pilot':str(pilot.resolve()) if pilot else None}


def validate_native_success(directory):
    report=json.loads((directory/'report.json').read_text(encoding='utf-8'))
    run=json.loads((directory/'run_manifest.json').read_text(encoding='utf-8'))
    if (report.get('clinical_accuracy') is not None or report.get('training_ready') is not False
        or report.get('primary_radius_mm') is not None or report.get('human_review_status')!='unreviewed'
        or not report.get('binary_mask_exported') or run.get('status')!='passed_engineering_unreviewed'
        or sha_file(directory/'report.json')!=run['report_sha256']):
        raise ValueError('Native engineering report contract failed')
    from mra.data.grid_proxy import physical_gate
    if (not physical_gate(report['physical_pairing']['checks'])
        or report['image_transfer']['source_foreground_centres_outside_target']!=0):
        raise ValueError('Native physical pairing/FOV gate failed')
    if not all(sha_file(directory/n)==h for n,h in run['snapshot_hashes'].items()):
        raise ValueError('Native source snapshot changed')
    for n,h in run['output_hashes'].items():
        if sha_file(directory/n)!=h: raise ValueError('Native output changed')
    refs=report.get('field_references',{})
    if refs!=run.get('field_references',{}): raise ValueError('Native reference manifest changed')
    for v in refs.values():
        if sha_file(Path(v['path']))!=v['sha256']: raise ValueError('Reused field payload changed')
    expected={f'{p}_radius_{str(r).replace(".","p")}mm_{k}.nii.gz'
        for p in ('native','image') for r in (0.3,0.6,1.0) for k in ('target','coverage','conflict','excluded')}
    if (set(run['output_hashes'])|set(refs))!=expected|{'native_mask.nii.gz','image_mask.nii.gz'}:
        raise ValueError('Native grid field/mask set incomplete')
    return report


def process_native_case(row,args,policy,on_update=None):
    out=args.output.resolve(); root=args.root.resolve()
    if row['status']!='pending': raise ValueError('Only pending native case may be processed')
    if shutil.disk_usage(out).free<policy['minimum_free_disk_bytes']: raise ValueError('Disk reserve reached')
    attempt=out/'cases'/row['asset_id']; attempt.mkdir(parents=True,exist_ok=False)
    members=row['selected_members']; row['status']='running'
    current={'directory':str(attempt.relative_to(out)),'started_utc':utc(),'stages':[],'backend':'native_mask_shared_nearest'}
    row['attempts'].append(current)
    if on_update: on_update()
    try:
        from mra.data.extract import SceneBundle
        actual=sha_file(root/row['source_path'])
        if row.get('source_sha256') and actual!=row['source_sha256']: raise ValueError('Source hash changed since registry')
        row['source_sha256']=actual
        with SceneBundle(root/row['source_path']) as scene:
            if members['image_role_override']:
                node=scene.node_for_member(members['image'])
                if node.tag!='Volume' or node.get('name')!=Path(members['image']).stem:
                    raise ValueError('Image role override does not match scalar node')
            row['selection_evidence']={'image_grid':scene.grid(members['image']).as_dict(),
                'mask_grid':scene.grid(members['mask']).as_dict(),'review_type':'automatic engineering; no expert review'}
        cached=row.get('cached_geometry')
        if cached:
            geo=Path(cached['directory'])
            if (sha_file(geo/'report.json')!=cached['report_sha256']
                or sha_file(geo/'run_manifest.json')!=cached['manifest_sha256']): raise ValueError('Cached geometry changed')
            previous=json.loads((geo/'run_manifest.json').read_text(encoding='utf-8')); cmd=previous['command']
            if previous['bundle_sha256']!=actual or any(cmd[cmd.index('--'+k+'-member')+1]!=members[k] for k in ('image','mask','model','markup')):
                raise ValueError('Cached geometry is not selected source/pair')
            current['cached_geometry']=cached
        else:
            geo=attempt/'geometry'
            cmd=[sys.executable,'-m','mra.data.extract','validate','--root',str(root),'--bundle',row['source_path'],
                '--schema',str(args.schema.resolve()),'--output',str(geo)]
            for k in ('image','mask','model','markup'): cmd+=['--'+k+'-member',members[k]]
            current['stages'].append(stage(cmd,geo,policy))
            if on_update: on_update()
            # Exit 1 with a complete strict diagnostic is not made a strict pass.
            if (current['stages'][-1]['returncode'] not in (0,1) or current['stages'][-1]['stopped_reason']
                or not (geo/'report.json').exists() or not (geo/'run_manifest.json').exists()):
                raise ValueError('Geometry execution failed or lacks complete diagnostics')
        proxy=attempt/'projection'
        cmd=[sys.executable,'-m','mra.data.grid_proxy','--root',str(root),'--owner',args.owner,'--geometry',str(geo),
            '--schema',str(args.schema.resolve()),'--policy',str(args.grid_policy.resolve()),
            '--projection-policy',str(args.projection_policy.resolve()),'--output',str(proxy)]
        reuse=row.get('reuse_proxy')
        if reuse:
            reused=Path(reuse['directory'])
            if (sha_file(reused/'report.json')!=reuse['report_sha256']
                or sha_file(reused/'run_manifest.json')!=reuse['manifest_sha256']): raise ValueError('Reuse evidence changed')
            cmd+=['--reuse-proxy',str(reused)]
        current['stages'].append(stage(cmd,proxy,policy))
        if on_update: on_update()
        if current['stages'][-1]['returncode']!=0: raise ValueError('Native projection stage failed; immutable log retained')
        report=validate_native_success(proxy); native=report['native_projection']
        row['status']='proxy_generated_unreviewed'
        row['result']={'projection_report':str((proxy/'report.json').relative_to(out)),
            'geometry_report':str(geo/'report.json'),'historical_strict_status':report['physical_pairing']['historical_strict_status'],
            'physical_pairing_checks':report['physical_pairing']['checks'],'native_radius_sensitivity':native['radius_sensitivity'],
            'image_radius_sensitivity':report['image_transfer']['radius_sensitivity'],
            'rejected_curves':[c for c in native['curves'] if not c['retained'] and c['state']!='grid_reference'],
            'binary_mask_exported':True,'proxy_reused':bool(reuse),'training_ready':False,'clinical_accuracy':None}
    except Exception as exc:
        row['status']='native_processing_requires_review'; row['result']={'reason':str(exc)}
        atomic_json(attempt/'failure.json',{'error':str(exc),'traceback':traceback.format_exc()})
    finally:
        current['finished_utc']=utc()
        for version in row['versions']:
            if version['model']==members['model'] and version['markup']==members['markup']:
                version['geometry_status']='physical_pairing_passed_unreviewed' if row['status']=='proxy_generated_unreviewed' else row['status']
                version['projection_status']=row['status']


def owned(root, owner):
    ticket = json.loads((root/'work_orders/017_corpus_projection/ticket.json').read_text(encoding='utf-8'))
    lock = json.loads((root/'work_orders/.claims/WO-017/owner.json').read_text(encoding='utf-8'))
    if ticket['owner'] != owner or ticket['status'] != 'in_progress' or lock['owner'] != owner:
        raise ValueError('WO-017 must be claimed by this owner')


def process_case(row, args, policy, on_update=None):
    if policy.get('backend')=='native_mask_shared_nearest':
        return process_native_case(row,args,policy,on_update)
    from mra.data.extract import SceneBundle
    out = args.output.resolve(); root = args.root.resolve()
    if row['status'] != 'pending': raise ValueError('Case is not pending; completed/rejected attempts are immutable')
    if shutil.disk_usage(out).free < policy['minimum_free_disk_bytes']: raise ValueError('Disk reserve reached')
    source = root/row['source_path']; members = row['selected_members']
    attempt = out/'cases'/row['asset_id']
    if attempt.exists(): raise ValueError('Case output exists without committed registry state; inspect before recovery')
    attempt.mkdir(parents=True)
    row['status'] = 'running'; row['source_sha256'] = sha_file(source)
    row['attempts'].append({'directory': str(attempt.relative_to(out)), 'started_utc': utc(), 'stages': []})
    current = row['attempts'][-1]
    if on_update: on_update()
    try:
        with SceneBundle(source) as scene:
            if members['image_role_override']:
                node = scene.node_for_member(members['image'])
                if node.tag != 'Volume' or node.get('name') != Path(members['image']).stem:
                    raise ValueError('Image filename override is not the corresponding scalar Volume')
            row['selection_evidence'] = {'image_node_tag':scene.node_for_member(members['image']).tag,
                'image_node_name':scene.node_for_member(members['image']).get('name'),
                'image_grid': scene.grid(members['image']).as_dict(), 'mask_grid':scene.grid(members['mask']).as_dict(),
                'role_review_type':'automatic engineering filename and MRML check; no expert review'}
        geo = attempt/'geometry'
        cmd = [sys.executable,'-m','mra.data.extract','validate','--root',str(root),'--bundle',row['source_path'],
            '--schema',str(args.schema.resolve()),'--output',str(geo)]
        for key in ('image','mask','model','markup'): cmd += ['--'+key+'-member', members[key]]
        current['stages'].append(stage(cmd,geo,policy))
        if on_update: on_update()
        if current['stages'][-1]['returncode'] != 0:
            row['status'] = 'geometry_requires_review'
            if (geo/'report.json').exists():
                report = json.loads((geo/'report.json').read_text(encoding='utf-8'))
                row['result'] = {'geometry_checks':report.get('checks'), 'geometry_report':str((geo/'report.json').relative_to(out)),
                    'crop_offset_in_image_ijk':report.get('crop_offset_in_image_ijk'),
                    'reason':'strict geometry gate did not pass; noninteger resampling may change voxel count legitimately'}
            else: row['result'] = {'reason':'geometry stage failed; see immutable stage log'}
            return
        geometry = validate_success(geo)
        proxy = attempt/'projection'
        cmd = [sys.executable,'-m','mra.data.projection','--root',str(root),'--validated-case',str(geo),
            '--schema',str(args.schema.resolve()),'--policy',str(args.projection_policy.resolve()),'--output',str(proxy)]
        current['stages'].append(stage(cmd,proxy,policy))
        if on_update: on_update()
        if current['stages'][-1]['returncode'] != 0:
            row['status'] = 'projection_requires_review'; row['result'] = {'reason':'projection stage failed; see immutable log'}; return
        report = validate_success(proxy,projection=True); verified_proxy_files(proxy,report)
        row['status'] = 'proxy_generated_unreviewed'
        row['result'] = {'geometry_report':str((geo/'report.json').relative_to(out)),
            'projection_report':str((proxy/'report.json').relative_to(out)), 'geometry_checks':geometry['checks'],
            'radius_sensitivity':report['radius_sensitivity'], 'curve_count':report['curve_count'],
            'retained_curve_count':report['retained_curve_count'],
            'rejected_curves':[c for c in report['curves'] if not c['retained'] and c['state']!='grid_reference'],
            'crop_offset_in_image_ijk':geometry['crop_offset_in_image_ijk'], 'training_ready':False}
    except Exception as exc:
        row['status'] = 'processing_requires_review'; row['result'] = {'reason':str(exc)}
        atomic_json(attempt/'failure.json', {'error':str(exc),'traceback':traceback.format_exc()})
    finally:
        current['finished_utc'] = utc()
        for version in row['versions']:
            if version['model'] == members['model'] and version['markup'] == members['markup']:
                version['geometry_status'] = 'passed' if row['status'] in ('proxy_generated_unreviewed','projection_requires_review') else row['status']
                version['projection_status'] = row['status']


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['init','process'])
    p.add_argument('--root',type=Path,default=Path.cwd()); p.add_argument('--output',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True); p.add_argument('--schema',type=Path,required=True)
    p.add_argument('--projection-policy',type=Path,required=True); p.add_argument('--policy',type=Path,required=True)
    p.add_argument('--owner',required=True); p.add_argument('--source',action='append',default=[])
    p.add_argument('--grid-policy',type=Path); p.add_argument('--prior-registry',type=Path)
    p.add_argument('--reuse-grid-pilot',type=Path)
    args = p.parse_args(); args.root = args.root.resolve(); args.output = args.output.resolve()
    owned(args.root,args.owner); files = files_for(args)
    policy = json.loads(args.policy.read_text(encoding='utf-8'))
    if policy['training_ready'] or policy['primary_radius_mm'] is not None or policy['human_review_status']!='unreviewed':
        raise ValueError('Only engineering policy supported')
    if policy.get('backend')=='native_mask_shared_nearest' and not args.grid_policy:
        raise ValueError('Native registry requires explicit grid policy')
    if (args.prior_registry or args.reuse_grid_pilot) and policy.get('backend')!='native_mask_shared_nearest':
        raise ValueError('Migration/reuse only admitted for native backend')
    if args.reuse_grid_pilot and not args.prior_registry and args.mode=='init': raise ValueError('Reuse pilot requires prior registry')
    if args.mode == 'init':
        args.output.mkdir(parents=True,exist_ok=False)
        registry = build_registry(json.loads(args.manifest.read_text(encoding='utf-8')),policy)
        if args.prior_registry:
            previous=json.loads((args.prior_registry.parent/'run_manifest.json').read_text(encoding='utf-8'))
            if previous['input_and_source_hashes']['manifest']!=sha_file(args.manifest): raise ValueError('Prior corpus input differs')
            migrate_history(registry,args.prior_registry,args.root,args.reuse_grid_pilot)
        snapshot = args.output/'snapshots'; snapshot.mkdir()
        for name,path in files.items(): shutil.copyfile(path,snapshot/name)
        atomic_json(args.output/'run_manifest.json', {'recorded_utc':utc(),'command':[sys.executable,*sys.argv],
            'input_and_source_hashes':{name:sha_file(path) for name,path in files.items()},
            'reference_files':{name:str(path) for name,path in files.items() if name in ('prior_registry','reuse_grid_pilot')},
            'patient_split':None,'seed':None,'model_weights':None,'clinical_accuracy':None})
        atomic_json(args.output/'registry.json',registry); atomic_json(args.output/'summary.json',summarize(registry))
    else:
        check_contract(args.output,files)
        if not args.source or len(set(args.source)) != len(args.source) or len(args.source)>policy['maximum_batch_cases']:
            raise ValueError('Provide distinct explicit sources within bounded batch limit')
        registry = json.loads((args.output/'registry.json').read_text(encoding='utf-8'))
        selected = [next(r for r in registry['asset_rows'] if r['source_path']==source) for source in args.source]
        if any(r['status']!='pending' for r in selected): raise ValueError('Only pending cases may be processed')
        claim = args.output/'runner.claim'; claim.mkdir()
        atomic_json(claim/'owner.json',{'owner':args.owner,'pid':os.getpid(),'started_utc':utc()})
        try:
            for row in selected:
                process_case(row,args,policy,on_update=lambda:atomic_json(args.output/'registry.json',registry))
                atomic_json(args.output/'registry.json',registry); atomic_json(args.output/'summary.json',summarize(registry))
                print(json.dumps({'source':row['source_path'],'status':row['status']},ensure_ascii=False),flush=True)
        finally:
            (claim/'owner.json').unlink(); claim.rmdir()
    print(json.dumps(summarize(registry),ensure_ascii=False,indent=2))
    return 0


if __name__ == '__main__': raise SystemExit(main())

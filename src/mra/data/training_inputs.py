"""Consume frozen engineering inputs; lazily cache only cases actually used."""
from __future__ import annotations
import json
from pathlib import Path
import shutil
from datetime import datetime, timezone
import numpy as np
import nibabel as nib
import nrrd
from mra.data.labels import LabelSchema, sha_file
from mra.data.extract import SceneBundle
from mra.evaluation.split_guard import load_partition

SCOPE = 'artifacts/WO-017/20261010-1524-role-freeze/scope_v2/frozen_initial_scope.json'
PARTITION = 'artifacts/WO-007/20261010-1524-grouping/proposal_v3/partition_proposal.json'
POLICY = 'configs/splits/engineering_proposal_v1.json'
LABELS = 'configs/labels/legacy41_v1.json'
IGNORE = -100

def save_json(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    temp.replace(path)

def verified(root, record):
    path = Path(root) / record['path']
    if sha_file(path) != record['sha256']:
        raise ValueError(f'Input hash changed: {path}')
    return path

def classmap(root):
    schema = LabelSchema.load(Path(root)/LABELS)
    classes = sorted((x for x in schema.classes.values() if x['legacy_id'] in schema.supported_ids),
                     key=lambda x: x['legacy_id'])
    return {'schema_version': 1, 'classes': [dict(train_index=i, legacy_id=x['legacy_id'], name=x['name'])
             for i,x in enumerate(classes)], 'ignore_index': IGNORE, 'export_background': 0,
            'export_unknown': 65535, 'semantic_background_channel': False,
            'label_schema_sha256': sha_file(Path(root)/LABELS)}

def field(root, supervision, name):
    if name in supervision.get('field_references', {}):
        ref = supervision['field_references'][name]
        # Historical references include a path and pinned digest.
        return {'path': ref['path'], 'sha256': ref.get('sha256', supervision['field_hashes'][name])}
    return {'path': str(Path(supervision['proxy_directory'])/name).replace('\\','/'),
            'sha256': supervision['field_hashes'][name]}

def build_manifest(root, output):
    root = Path(root).resolve(); output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    scope = json.loads((root/SCOPE).read_text(encoding='utf-8'))
    partition = load_partition(root/SCOPE, root/PARTITION, root/POLICY)
    rows = []
    for asset in scope['assets']:
        assignment = partition['asset_assignments'][asset['source_path']]
        if assignment['use'] not in {'development_train','development_validation'}:
            continue
        if asset['state'] != 'proxy_generated_unreviewed':
            raise ValueError('Development asset lacks admissible supervision')
        s = asset['supervision']
        fields = {'mask': field(root,s,'image_mask.nii.gz')}
        fields.update({k:field(root,s,f'image_radius_0p6mm_{k}.nii.gz') for k in ('target','coverage','conflict','excluded')})
        for ref in fields.values():
            if not (root/ref['path']).is_file():
                raise FileNotFoundError(ref['path'])
        rows.append({'case_id':asset['asset_id'], 'source_path':asset['source_path'],
            'source_sha256':asset['source_sha256'], 'use':assignment['use'],
            'constraint_group':assignment['constraint_component_key'],
            'image_member':asset['selected_members']['image'], 'image_grid':s['image_grid'],
            'fields':fields, 'paired_centerlines':s['paired_centerlines'],
            'markup_member':asset['selected_members']['markup'], 'curve_exclusions':s['curve_exclusions'],
            'semantic_truth_level':asset['semantic_truth_level'], 'mask_expert_verified':False})
    rows.sort(key=lambda x:x['source_path'])
    cmap = classmap(root); save_json(output/'classmap.json', cmap)
    groups = {use:{x['constraint_group'] for x in rows if x['use']==use}
              for use in ('development_train','development_validation')}
    if groups['development_train'] & groups['development_validation']:
        raise ValueError('Cross-partition group leakage')
    bindings = {str((root/p).resolve()):sha_file(root/p) for p in (SCOPE,PARTITION,POLICY,LABELS)}
    manifest = {'schema_version':1,'created_utc':datetime.now(timezone.utc).isoformat(),
        'root':str(root),'rows':rows,'classmap':{'path':str(output/'classmap.json'),'sha256':sha_file(output/'classmap.json')},
        'input_bindings':bindings,'primary_radius_mm':0.6,'feasibility_only':True,
        'patient_independence_verified':False,'training_release':'requires WO-021 protocol',
        'counts':{use:sum(x['use']==use for x in rows) for use in groups},
        'cache_strategy':'lazy original-grid float32 image plus reference masks; no new proxy projection'}
    if manifest['counts'] != {'development_train':58,'development_validation':15}:
        raise ValueError('Unexpected frozen development counts')
    save_json(output/'training_manifest.json',manifest)
    return manifest

def load_manifest(path):
    doc = json.loads(Path(path).read_text(encoding='utf-8')); root = Path(doc['root'])
    for filename, digest in doc['input_bindings'].items():
        if sha_file(Path(filename)) != digest:
            raise ValueError('Frozen input changed')
    verified(root,doc['classmap'])
    groups = {}
    for row in doc['rows']:
        if row['use'] not in {'development_train','development_validation'}:
            raise ValueError('Non-development data in manifest')
        group = row['constraint_group']
        if group in groups and groups[group] != row['use']:
            raise ValueError('Derived version crosses partition')
        groups[group] = row['use']
    return doc

def map_semantics(target, coverage, conflict, excluded, cmap):
    result = np.full(target.shape,IGNORE,dtype=np.int16)
    valid = coverage.astype(bool) & ~conflict.astype(bool) & ~excluded.astype(bool)
    for entry in cmap['classes']:
        result[valid & (target==entry['legacy_id'])] = entry['train_index']
    return result

def read_grid_field(root, ref, grid):
    path = verified(root,ref); image = nib.load(path)
    if list(image.shape)!=grid['shape'] or not np.allclose(image.affine,grid['ijk_to_world_ras_mm'],atol=1e-5,rtol=0):
        raise ValueError('Supervision grid differs from TOF')
    if image.header.get_xyzt_units()[0]!='mm':
        raise ValueError('Physical units not mm')
    return np.asarray(image.dataobj)

def prepare_case(manifest, row, cache_root):
    root=Path(manifest['root']); cache=Path(cache_root)/row['case_id']
    contract = {'row':row,'classmap_sha256':manifest['classmap']['sha256'], 'normalization':'input-only sampled percentiles 0.5/99.5, clipped [0,1]', 'version':1}
    meta=cache/'cache.json'
    if meta.exists():
        old=json.loads(meta.read_text(encoding='utf-8'))
        if old['contract']!=contract:
            raise ValueError('Existing cache belongs to another input contract')
        for name,digest in old['file_hashes'].items():
            if sha_file(cache/name)!=digest: raise ValueError('Cached array changed')
        return cache
    if cache.exists(): raise ValueError('Incomplete cache: inspect rather than overwriting')
    if shutil.disk_usage(root).free < 30*1024**3: raise RuntimeError('Less than 30GiB free')
    cache.mkdir(parents=True)
    source=root/row['source_path']
    if sha_file(source)!=row['source_sha256']:raise ValueError('Source archive changed')
    with SceneBundle(source) as scene:
        grid=scene.grid(row['image_member'])
        if list(grid.shape)!=row['image_grid']['shape'] or not np.allclose(grid.affine_ras,row['image_grid']['ijk_to_world_ras_mm'],atol=1e-8,rtol=0):
            raise ValueError('Image grid changed')
        raw=scene.extract_member(row['image_member'],cache/'source_member')
    data,header=nrrd.read(str(raw),index_order='F')
    if data.shape!=grid.shape: raise ValueError('Image payload shape mismatch')
    samples=data[::7,::7,::3].astype(np.float32).ravel()
    if not np.isfinite(samples).all():raise ValueError('Nonfinite image')
    low,high=np.percentile(samples,[0.5,99.5]); del samples
    if high<=low:raise ValueError('Constant image')
    norm=np.lib.format.open_memmap(cache/'image.npy',mode='w+',dtype=np.float32,shape=data.shape)
    for k in range(data.shape[2]):
        plane=data[:,:,k].astype(np.float32)
        if not np.isfinite(plane).all():raise ValueError('Nonfinite image payload')
        norm[:,:,k]=np.clip((plane-low)/(high-low),0,1)
    norm.flush(); del norm,data,plane
    mask=read_grid_field(root,row['fields']['mask'],row['image_grid'])
    if not np.isin(mask,[0,1]).all():raise ValueError('Nonbinary reference')
    np.save(cache/'mask.npy',mask.astype(np.uint8))
    target=read_grid_field(root,row['fields']['target'],row['image_grid'])
    coverage=read_grid_field(root,row['fields']['coverage'],row['image_grid'])
    conflict=read_grid_field(root,row['fields']['conflict'],row['image_grid'])
    excluded=read_grid_field(root,row['fields']['excluded'],row['image_grid'])
    cmap=json.loads(verified(root,manifest['classmap']).read_text(encoding='utf-8'))
    semantic=map_semantics(target,coverage,conflict,excluded,cmap)
    if np.any((semantic!=IGNORE)&(mask==0)):raise ValueError('Semantic supervision outside reference mask')
    np.save(cache/'semantic.npy',semantic)
    # Small coordinate pools for fast balanced sampling; no full-volume GPU copy.
    np.save(cache/'named.npy',np.argwhere(semantic!=IGNORE).astype(np.int32))
    np.save(cache/'unnamed.npy',np.argwhere((mask>0)&(semantic==IGNORE)).astype(np.int32))
    counts={'reference_vessel_voxels':int((mask>0).sum()),'semantic_voxels':int((semantic!=IGNORE).sum())}
    del mask,target,coverage,conflict,excluded,semantic
    names=['image.npy','mask.npy','semantic.npy','named.npy','unnamed.npy']
    info={'contract':contract,'grid':grid.as_dict(),'normalization':{'low':float(low),'high':float(high)},
          'counts':counts,'file_hashes':{name:sha_file(cache/name) for name in names}}
    save_json(meta,info)
    # Raw member is not part of the cache contract; retain it for provenance.
    return cache

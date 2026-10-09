"""Native-mask proxy projection and synchronized categorical grid transfer.

Separate immutable historical strict rejection from pairing/coverage diagnostics.
No extrapolation, background supervision, radius choice, or clinical truth claim.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import numpy as np
from scipy.ndimage import affine_transform
from scipy.spatial import cKDTree
from mra.data.labels import IGNORE_INDEX, LabelSchema, sha_file
from mra.geometry.space import Grid, points_to_ras
from mra.data.projection import project_curves

FIELDS = ('target', 'coverage', 'conflict', 'excluded')


def physical_gate(checks):
    # Bounds/coverage are evaluated per curve; never turn them into positive votes.
    required = ('anchor_pairing', 'roundtrip', 'nonempty_mask')
    return all(checks.get(k) is True for k in required)


def transfer_proxy(mask, source, target, ijk, outcomes):
    """Use the same nearest source voxel for every field at each target centre.

    Voxel cells have half-open nearest-index bounds [-.5, size-.5). A floating
    point tie follows floor(index+.5). The source foreground must fit in the
    target FOV. Changes of voxel counts are diagnostic, not proof of correctness.
    """
    if mask.dtype != np.bool_ or mask.shape != source.shape:
        raise ValueError('Need boolean native mask matching source grid')
    if not np.array_equal(ijk, np.argwhere(mask)):
        raise ValueError('Proxy rows must match native mask in C index order')
    target_indices = np.floor(target.to_ijk(source.to_world(ijk))+.5).astype(np.int64)
    valid = ((target_indices >= 0) & (target_indices < target.shape)).all(axis=1)
    if not valid.all():
        raise ValueError('Source foreground lies outside target field of view')
    mapping = np.linalg.inv(source.affine_ras) @ target.affine_ras
    target_mask = affine_transform(mask, mapping[:3,:3], offset=mapping[:3,3],
        output_shape=target.shape, order=0, mode='grid-constant', cval=0, prefilter=False)
    target_ijk = np.argwhere(target_mask)
    selected = np.floor(source.to_ijk(target.to_world(target_ijk))+.5).astype(np.int64)
    if not ((selected >= 0) & (selected < source.shape)).all():
        raise ValueError('Nearest mask resampling and field mapping disagree at boundary')
    keys = np.ravel_multi_index(ijk.T, source.shape)
    mapped_keys = np.ravel_multi_index(selected.T, source.shape)
    rows = np.searchsorted(keys, mapped_keys)
    if np.any(rows >= len(keys)) or not np.array_equal(keys[rows], mapped_keys):
        raise ValueError('Mapped foreground has no native proxy row')
    transferred, counts = [], []
    for outcome in outcomes:
        if any(np.asarray(outcome[k]).shape != (len(ijk),) for k in FIELDS):
            raise ValueError('Proxy field dimensions differ')
        coverage, conflict, excluded = (np.asarray(outcome[k]) for k in FIELDS[1:])
        targets = np.asarray(outcome['target'])
        if (any(a.dtype != np.bool_ for a in (coverage,conflict,excluded))
            or targets.dtype.kind not in 'iu' or np.any(coverage & (conflict | excluded))
            or np.any(targets[~coverage] != IGNORE_INDEX) or np.any(targets[coverage] <= 0)):
            raise ValueError('Invalid coverage/ignore/conflict/exclusion contract')
        converted = {'radius_mm': outcome['radius_mm'], **{k: outcome[k][rows].copy() for k in FIELDS}}
        transferred.append(converted)
        counts.append({'radius_mm': outcome['radius_mm'],
            'covered_voxels':int(converted['coverage'].sum()),
            'conflict_voxels':int(converted['conflict'].sum()),
            'excluded_voxels':int(converted['excluded'].sum()),
            'uncovered_voxels':int((~converted['coverage']).sum()),
            'coverage_fraction_of_mask':float(converted['coverage'].mean()) if len(rows) else None,
            'native_proxy_rows_not_sampled':int(len(ijk)-len(np.unique(rows)))})
    report = {'source_mask_voxels':int(mask.sum()), 'target_mask_voxels':int(target_mask.sum()),
        'source_foreground_centres_outside_target':int((~valid).sum()),
        'target_to_source_ijk':mapping.tolist(), 'image_grid':target.as_dict(),
        'radius_sensitivity':counts, 'interpolation':'shared nearest source index; floor(ijk+.5)',
        'voxel_cell_domain':'[-0.5,size-0.5); outside remains unknown',
        'clinical_accuracy':None, 'training_ready':False, 'primary_radius_mm':None}
    return target_ijk, transferred, report


def load_native(args):
    """Re-read source data and verify historical cache/provenance before reuse."""
    import nrrd
    from mra.data.extract import SceneBundle
    old = args.geometry
    history = json.loads((old/'report.json').read_text(encoding='utf-8'))
    provenance = json.loads((old/'run_manifest.json').read_text(encoding='utf-8'))
    for name, digest in provenance['source_hashes'].items():
        if sha_file(old/name) != digest: raise ValueError('Historical snapshot changed')
    if sha_file(args.schema) != provenance['label_schema_sha256']:
        raise ValueError('Schema changed since geometry attempt')
    bundle = Path(history['bundle'])
    if not bundle.is_absolute(): bundle = args.root/bundle
    if sha_file(bundle) != provenance['bundle_sha256']: raise ValueError('Source MRB changed')
    command = provenance['command']
    members = {k:command[command.index('--'+k+'-member')+1] for k in ('image','mask','model','markup')}
    schema = LabelSchema.load(args.schema)
    with SceneBundle(bundle) as scene:
        if hashlib.sha256(scene.scene_bytes).hexdigest() != provenance['scene_sha256']:
            raise ValueError('Scene changed')
        image, grid = scene.grid(members['image']), scene.grid(members['mask'])
        for key,g in [('image_grid',image),('mask_grid',grid)]:
            if (list(g.shape) != history[key]['shape'] or not np.allclose(g.affine_ras,
                history[key]['ijk_to_world_ras_mm'],atol=1e-10,rtol=0)):
                raise ValueError('Historical grid differs from source')
        raw = old/'selected_members'/Path(members['mask']).name
        digest = provenance['mask_member_sha256']
        if sha_file(raw) != digest or hashlib.sha256(scene.zip.read(members['mask'])).hexdigest() != digest:
            raise ValueError('Cached or source mask changed')
        data, header = nrrd.read(str(raw),index_order='F')
        dirs = np.asarray(header['space directions'],dtype=float)
        for axis in reversed(np.flatnonzero(~np.isfinite(dirs).all(axis=1))):
            data = np.squeeze(data,axis=int(axis))
        if data.shape != grid.shape or data.dtype.kind not in 'biu': raise ValueError('Invalid categorical mask')
        mask = data > 0
        points, curves, model_sha = scene.model(members['model'])
        payload = scene.zip.read(members['markup'])
        if model_sha != provenance['model_sha256'] or hashlib.sha256(payload).hexdigest() != provenance['markup_sha256']:
            raise ValueError('Model/markup changed')
        markups = json.loads(payload)['markups']
        if len(markups) != 1: raise ValueError('Need one markup')
        markup = markups[0]; cps = markup['controlPoints']
        if len(cps) != len(curves) or any(cp.get('positionStatus') != 'defined' for cp in cps):
            raise ValueError('Undefined or unmatched anchors')
        anchors = points_to_ras([cp['position'] for cp in cps],markup['coordinateSystem'],scene.transform(members['markup']))
        distances = np.array([cKDTree(points[c]).query(a)[0] for c,a in zip(curves,anchors)])
        roundtrip = float(np.linalg.norm(image.to_world(image.to_ijk(points))-points,axis=1).max())
        checks = {'anchor_pairing':bool(distances.max() < .001), 'roundtrip':roundtrip < 1e-6,
                  'nonempty_mask':bool(mask.any())}
        if not physical_gate(checks): raise ValueError('Recomputed physical pairing gate failed')
        if int(mask.sum()) != history['mask_voxels']: raise ValueError('Historical mask count changed')
        references = [(points[c],cp.get('label')) for c,cp in zip(curves,cps)]
        parents = {v:scene.transform(v).tolist() for v in members.values()}
    return mask,grid,image,references,schema,{'checks':checks,'anchor_to_curve_max_mm':float(distances.max()),
        'roundtrip_all_model_points_max_mm':roundtrip,'parent_transforms':parents,
        'historical_strict_status':history['status'],'historical_strict_checks':history['checks'],
        'bundle_sha256':provenance['bundle_sha256'],'members':members}


def save_field(output, grid, ijk, values, name, fill, dtype):
    import nibabel as nib
    array = np.full(grid.shape,fill,dtype=dtype); array[tuple(ijk.T)] = values
    image = nib.Nifti1Image(array,grid.affine_ras); image.header.set_xyzt_units('mm'); image.set_sform(grid.affine_ras,code=1)
    path = output/(name+'.nii.gz'); nib.save(image,path)
    # Verify actual on-disk payload, affine, units, dtype. Release each full array.
    readback = nib.load(path)
    if (readback.shape != grid.shape or readback.header.get_xyzt_units()[0] != 'mm'
        or readback.get_data_dtype() != np.dtype(dtype)
        or not np.allclose(readback.affine,grid.affine_ras,atol=1e-5,rtol=0)
        or not np.array_equal(np.asarray(readback.dataobj),array)):
        raise ValueError('Saved field readback failed')
    return sha_file(path)


def verified_reuse(directory, geometry, schema, projection_policy, pairing, native_grid, image_grid):
    """Admit an explicit cached proxy only after binding its inputs and payloads.

    Reuse never changes the old report, clinical review, policy, or execution hash.
    Binary masks will be independently derived with the current grid kernel.
    """
    report=json.loads((directory/'report.json').read_text(encoding='utf-8'))
    run=json.loads((directory/'run_manifest.json').read_text(encoding='utf-8'))
    if (report.get('policy_version') not in ('mra-native-mask-grid-proxy-v1','mra-native-mask-grid-proxy-v1.1')
        or report.get('clinical_accuracy') is not None or report.get('training_ready') is not False
        or report.get('primary_radius_mm') is not None or report.get('human_review_status')!='unreviewed'
        or run.get('status')!='passed_engineering_unreviewed'):
        raise ValueError('Cannot reuse unverified or clinically promoted proxy')
    if (set(run['input_hashes'])!={'report.json','run_manifest.json'}
        or run['bundle_sha256']!=pairing['bundle_sha256'] or sha_file(directory/'report.json')!=run['report_sha256']
        or any(sha_file(geometry/n)!=h for n,h in run['input_hashes'].items())
        or sha_file(schema)!=run['snapshot_hashes']['schema.json']
        or sha_file(projection_policy)!=run['snapshot_hashes']['projection_policy.json']):
        raise ValueError('Cached proxy input binding changed')
    if (not all(sha_file(directory/n)==h for n,h in run['snapshot_hashes'].items())
        or not all(sha_file(directory/n)==h for n,h in run['output_hashes'].items())):
        raise ValueError('Cached proxy snapshot or payload changed')
    expected={f'{prefix}_radius_{str(r).replace(".","p")}mm_{key}.nii.gz'
        for prefix in ('native','image') for r in (0.3,0.6,1.0) for key in FIELDS}
    if not expected.issubset(run['output_hashes']) or report['file_hashes']!=run['output_hashes']:
        raise ValueError('Cached proxy field set incomplete')
    for prior,current in [(report['native_grid'],native_grid),(report['image_transfer']['image_grid'],image_grid)]:
        if (prior['shape']!=list(current.shape) or not np.allclose(prior['ijk_to_world_ras_mm'],current.affine_ras,atol=1e-10,rtol=0)):
            raise ValueError('Cached proxy grid changed')
    references={n:{'path':str((directory/n).resolve()),'sha256':run['output_hashes'][n]} for n in sorted(expected)}
    record={'directory':str(directory.resolve()),'report_sha256':sha_file(directory/'report.json'),
        'run_manifest_sha256':sha_file(directory/'run_manifest.json'),'executed_policy_version':report['policy_version'],
        'executed_snapshot_hashes':run['snapshot_hashes'],'computation':'verified reuse, no curve projection repeated'}
    return report,references,record


def run(args):
    from mra.data.corpus_projection import owned, atomic_json
    owned(args.root,args.owner)
    policy = json.loads(args.policy.read_text(encoding='utf-8'))
    expected = {'clinical_accuracy':None,
        'training_ready':False,'primary_radius_mm':None,'human_review_status':'unreviewed'}
    if any(policy.get(k) != v for k,v in expected.items()): raise ValueError('Invalid engineering grid policy')
    if policy['policy_version'] not in ('mra-native-mask-grid-proxy-v1','mra-native-mask-grid-proxy-v1.1'):
        raise ValueError('Unsupported grid policy')
    with_masks=policy['policy_version']=='mra-native-mask-grid-proxy-v1.1'
    reuse=getattr(args,'reuse_proxy',None)
    if with_masks and policy.get('save_binary_grid_masks') is not True: raise ValueError('v1.1 requires binary grid masks')
    if reuse and not with_masks: raise ValueError('Explicit reuse only supported with binary mask export')
    frozen = json.loads(args.projection_policy.read_text(encoding='utf-8'))
    if (frozen['policy_version'] != 'mra-proxy-projection-v1.2' or frozen['primary_radius_mm'] is not None
        or frozen['automatic_background_supervision'] or frozen['mask_connectivity'] != 6):
        raise ValueError('Need frozen native conservative policy')
    if shutil.disk_usage(args.root).free < 30*1024**3: raise ValueError('Disk reserve below 30GiB')
    args.output.mkdir(parents=True,exist_ok=False)
    paths = {'grid_proxy.py':Path(__file__),'projection.py':args.root/'src/mra/data/projection.py',
        'extract.py':args.root/'src/mra/data/extract.py','space.py':args.root/'src/mra/geometry/space.py',
        'corpus_projection.py':args.root/'src/mra/data/corpus_projection.py',
        'labels.py':args.root/'src/mra/data/labels.py','schema.json':args.schema,'policy.json':args.policy,
        'projection_policy.json':args.projection_policy,'software-lock.txt':args.root/'environment/requirements-lock.txt'}
    hashes = {}
    for name,path in paths.items():
        (args.output/name).write_bytes(path.read_bytes()); hashes[name] = sha_file(path)
    manifest = {'recorded_utc':datetime.now(timezone.utc).isoformat(),'command':[sys.executable,*sys.argv],
        'snapshot_hashes':hashes,'input_hashes':{n:sha_file(args.geometry/n) for n in ('report.json','run_manifest.json')},
        'patient_split':None,'seed':None,'model_weights':None,'clinical_accuracy':None,'status':'running'}
    atomic_json(args.output/'run_manifest.json',manifest)
    mask,grid,image,refs,schema,pairing = load_native(args)
    field_references={}; reuse_record=None
    if reuse:
        old,field_references,reuse_record=verified_reuse(reuse,args.geometry,args.schema,args.projection_policy,pairing,grid,image)
        ijk=np.argwhere(mask)
        target_ijk,_,new_transfer=transfer_proxy(mask,grid,image,ijk,[])
        native=old['native_projection']; transfer=old['image_transfer']; outcomes=[]; converted=[]
        if (new_transfer['source_mask_voxels']!=transfer['source_mask_voxels']
            or new_transfer['target_mask_voxels']!=transfer['target_mask_voxels']):
            raise ValueError('Cached proxy and recomputed binary masks differ')
    else:
        ijk,outcomes,native = project_curves(mask,grid,refs,schema,frozen['radii_mm'],
            frozen['max_curve_sample_step_mm'],frozen['ray_sample_step_mm'])
        target_ijk,converted,transfer = transfer_proxy(mask,grid,image,ijk,outcomes)
    file_hashes = {}
    for prefix,g,coords,results in [('native',grid,ijk,outcomes),('image',image,target_ijk,converted)]:
        if with_masks:
            name=prefix+'_mask'
            file_hashes[name+'.nii.gz']=save_field(args.output,g,coords,np.ones(len(coords),dtype=np.uint8),name,0,np.uint8)
        for result in results:
            token = str(result['radius_mm']).replace('.','p')
            for key in FIELDS:
                name = f'{prefix}_radius_{token}mm_{key}'
                file_hashes[name+'.nii.gz'] = save_field(args.output,g,coords,result[key],name,
                    IGNORE_INDEX if key=='target' else 0,np.int16 if key=='target' else np.uint8)
    report = {'policy_version':policy['policy_version'],'label_version':schema.document['label_version'],
        'physical_pairing':pairing,'native_grid':grid.as_dict(),'native_projection':native,
        'image_transfer':transfer,'clinical_accuracy':None,'primary_radius_mm':None,'training_ready':False,
        'human_review_status':'unreviewed','file_hashes':file_hashes,'field_references':field_references,
        'proxy_reuse':reuse_record,'binary_mask_exported':with_masks,
        'limitations':['Curve-derived proxy only; no dense expert truth or accuracy.',
            'Nearest grid conversion can remove thin structures or create adjacency; no topology guarantee.',
            'Historical strict rejection remains unchanged; per-curve exclusion still requires review.',
            'No patient deduplication or frozen evaluation split.']}
    atomic_json(args.output/'report.json',report)
    manifest.update(status='passed_engineering_unreviewed',bundle_sha256=pairing['bundle_sha256'],
        output_hashes=file_hashes,field_references=field_references,proxy_reuse=reuse_record,
        report_sha256=sha_file(args.output/'report.json'))
    atomic_json(args.output/'run_manifest.json',manifest)
    print(json.dumps({'pairing':pairing['checks'],'native_radii':native['radius_sensitivity'],
        'image_transfer':transfer,'saved_fields':len(file_hashes),'clinical_accuracy':None},ensure_ascii=False,indent=2))
    return 0


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path.cwd())
    for name in ('geometry','schema','policy','projection-policy','output'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--owner',required=True)
    p.add_argument('--reuse-proxy',type=Path)
    args=p.parse_args(); args.root=args.root.resolve()
    return run(args)


if __name__=='__main__': raise SystemExit(main())

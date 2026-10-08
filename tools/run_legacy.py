"""Bounded, read-only legacy inference adapter. No claim of original trainer reproduction."""
from __future__ import annotations
import argparse
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from mra.data.labels import sha_file


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def m1_worker(config, output, probe_only):
    import numpy as np
    import torch
    from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor
    from nnunetv2.utilities.plans_handling.plans_handler import PlansManager
    from nnunetv2.utilities.label_handling.label_handling import determine_num_input_channels
    from nnunetv2.training.nnUNetTrainer.nnUNetTrainer import nnUNetTrainer
    torch.set_num_threads(config['cpu_threads'])
    torch.manual_seed(config['seed']); np.random.seed(config['seed'])
    if not torch.cuda.is_available(): raise RuntimeError('This bounded configuration requires CUDA')
    device = torch.device('cuda:0'); torch.cuda.set_device(device); torch.cuda.init()
    torch.cuda.reset_peak_memory_stats(device)
    model = ROOT / config['legacy_root'] / config['segmentation_model']
    checkpoint = torch.load(model / config['segmentation_checkpoint'], map_location='cpu')
    plans = json.loads((model / 'plans.json').read_text(encoding='utf-8'))
    dataset = json.loads((model / 'dataset.json').read_text(encoding='utf-8'))
    stored_plans = checkpoint['init_args']['plans']
    compared = copy.deepcopy(plans)
    configuration = checkpoint['init_args']['configuration']
    external_batch = compared['configurations'][configuration]['batch_size']
    checkpoint_batch = stored_plans['configurations'][configuration]['batch_size']
    compared['configurations'][configuration]['batch_size'] = checkpoint_batch
    if stored_plans != compared or checkpoint['init_args']['dataset_json'] != dataset:
        raise ValueError('Inference-relevant plans/dataset disagree with checkpoint initialization')
    predictor = nnUNetPredictor(tile_step_size=config['tile_step_size'], use_gaussian=True,
        use_mirroring=config['mirroring'], perform_everything_on_device=config['gpu_accumulation'],
        device=device, verbose=True, verbose_preprocessing=True, allow_tqdm=True)
    try:
        predictor.initialize_from_trained_model_folder(str(model), [0], Path(config['segmentation_checkpoint']).name)
        original_loader = {'status': 'available'}
    except RuntimeError as exc:
        if 'Unable to locate trainer class' not in str(exc): raise
        original_loader = {'status': 'blocked_missing_trainer', 'error': str(exc)}
    manager = PlansManager(plans)
    cm = manager.get_configuration(checkpoint['init_args']['configuration'])
    if cm.network_arch_class_name != 'dynamic_network_architectures.architectures.unet.PlainConvUNet':
        raise ValueError('Only explicitly audited PlainConvUNet adapter supported')
    network = nnUNetTrainer.build_network_architecture(cm.network_arch_class_name,
        cm.network_arch_init_kwargs, cm.network_arch_init_kwargs_req_import,
        determine_num_input_channels(manager, cm, dataset), manager.get_label_manager(dataset).num_segmentation_heads,
        enable_deep_supervision=False)
    result = network.load_state_dict(checkpoint['network_weights'], strict=True)
    network.eval()
    audit = {'original_loader': original_loader, 'adapter_status': 'strict_weights_loaded',
        'trainer': checkpoint['trainer_name'], 'epoch': checkpoint.get('current_epoch'),
        'architecture': cm.network_arch_class_name, 'patch_size': cm.patch_size,
        'missing_keys': result.missing_keys, 'unexpected_keys': result.unexpected_keys,
        'parameter_count': sum(p.numel() for p in network.parameters()),
        'device': torch.cuda.get_device_name(device), 'clinical_accuracy': None,
        'original_trainer_equivalence': None,
        'batch_size_difference': {'checkpoint': checkpoint_batch, 'external': external_batch,
            'policy': 'only this training batch field may differ; inference uses one sliding-window tile'},
        'all_other_plan_fields_equal': True}
    save(output / 'm1_architecture.json', audit)
    if probe_only:
        network.to(device)
        with torch.inference_mode(), torch.autocast('cuda', dtype=torch.float16):
            logits = network(torch.zeros((1, 1, *cm.patch_size), device=device))
        torch.cuda.synchronize(device)
        if tuple(logits.shape) != (1, 2, *cm.patch_size) or not torch.isfinite(logits).all():
            raise ValueError('Patch shape or finite logits failed')
        audit.update(adapter_status='strict_weights_and_plan_patch_forward_passed', logits_shape=list(logits.shape),
            peak_allocated_bytes=torch.cuda.max_memory_allocated(device), peak_reserved_bytes=torch.cuda.max_memory_reserved(device))
        save(output / 'm1_architecture.json', audit)
        return
    predictor.manual_initialization(network, manager, cm, [checkpoint['network_weights']], dataset,
        checkpoint['trainer_name'] + ' [plans adapter; original unavailable]', checkpoint.get('inference_allowed_mirroring_axes'))
    io = manager.image_reader_writer_class()
    # Windows ITK cannot reliably open Unicode paths. Route identical bytes
    # through a private local ASCII temp directory; official reader/writer keep
    # the original orientation and nnU-Net axis ordering.
    temp_base = Path(tempfile.gettempdir()).resolve()
    if not str(temp_base).isascii(): raise ValueError('ITK requires an ASCII local temporary path')
    with tempfile.TemporaryDirectory(prefix='mra_io_', dir=temp_base) as folder:
        temp = Path(folder).resolve()
        if temp.parent != temp_base or not temp.name.startswith('mra_io_'): raise ValueError('Unsafe temporary directory')
        staged = temp / '7001_TOF.nii.gz'; source = output / 'input/7001_TOF.nii.gz'
        shutil.copyfile(source, staged)
        if sha_file(staged) != sha_file(source): raise ValueError('ASCII staging changed image bytes')
        image, properties = io.read_images([str(staged)])
        predictor.predict_single_npy_array(image, properties, output_file_truncated=str(temp / '7001_mask'))
        shutil.copyfile(temp / '7001_mask.nii.gz', output / 'm1/7001_mask.nii.gz')
    audit['io_routing'] = 'identical NIfTI bytes in private ASCII local temp; official SimpleITKIO; output copied back'
    audit.update(adapter_status='single_case_inference_finished', peak_allocated_bytes=torch.cuda.max_memory_allocated(device),
        peak_reserved_bytes=torch.cuda.max_memory_reserved(device))
    save(output / 'm1_architecture.json', audit)


def prepare_image(config, output):
    import numpy as np
    import nibabel as nib
    import nrrd
    from mra.data.extract import SceneBundle
    case = ROOT / config['geometry_case']
    report = json.loads((case / 'report.json').read_text(encoding='utf-8'))
    manifest = json.loads((case / 'run_manifest.json').read_text(encoding='utf-8'))
    if report['status'] != 'passed' or not all(report['checks'].values()):
        raise ValueError('Passed geometry validation required')
    bundle = ROOT / report['bundle']
    if sha_file(bundle) != manifest['bundle_sha256']: raise ValueError('Bundle changed')
    command = manifest['command']; member = command[command.index('--image-member')+1]
    with SceneBundle(bundle) as scene:
        grid = scene.grid(member)
        if list(grid.shape) != report['image_grid']['shape'] or not np.allclose(grid.affine_ras,
                report['image_grid']['ijk_to_world_ras_mm'], atol=1e-10, rtol=0): raise ValueError('Image grid changed')
        path = scene.extract_member(member, output / 'input')
        scene_hash = __import__('hashlib').sha256(scene.scene_bytes).hexdigest()
    data, _ = nrrd.read(str(path), index_order='F')
    if data.shape != grid.shape or not np.isfinite(data).all(): raise ValueError('Invalid TOF payload')
    image = nib.Nifti1Image(data, grid.affine_ras); image.header.set_xyzt_units('mm'); image.set_sform(grid.affine_ras, code=1)
    target = output / 'input/7001_TOF.nii.gz'; nib.save(image, target)
    reread = nib.load(target)
    if reread.shape != grid.shape or not np.allclose(reread.affine, grid.affine_ras, atol=1e-5, rtol=0):
        raise ValueError('TOF export changed grid')
    save(output / 'input_record.json', {'bundle': str(bundle), 'bundle_sha256': manifest['bundle_sha256'],
        'member': member, 'member_sha256': sha_file(path), 'scene_sha256': scene_hash,
        'image_sha256': sha_file(target), 'grid': grid.as_dict(),
        'geometry_report_sha256': sha_file(case / 'report.json'), 'scope': 'existing MRB interpTOF native grid; not raw DICOM'})


def run_stage(command, name, output, timeout):
    started = time.perf_counter()
    env = os.environ.copy(); env.update(PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1',
        nnUNet_compile='false', OMP_NUM_THREADS='4', MKL_NUM_THREADS='4')
    for key in ('nnUNet_raw', 'nnUNet_preprocessed', 'nnUNet_results'): env[key] = str(output / 'nnunet_paths' / key)
    with (output / (name + '.log')).open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env)
        state = {'stage': name, 'pid': process.pid, 'command': command, 'started_utc': datetime.now(timezone.utc).isoformat(),
            'budget_seconds': timeout, 'status': 'running'}
        save(output / 'process.json', state)
        try: code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Only our own child. Windows /T ends any workers belonging to this stage.
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True)
            process.wait(); code = -1
        state.update(status='passed' if code == 0 else 'failed', returncode=code, seconds=time.perf_counter()-started)
        save(output / 'process.json', state)
    if code: raise RuntimeError(f'{name} failed with {code}; see {name}.log')
    return state


def verify_pipeline(config, output):
    import nibabel as nib
    import numpy as np
    import pandas as pd
    from mra.data.labels import LabelSchema
    schema = LabelSchema.load(ROOT / 'configs/labels/legacy41_v1.json')
    inp = nib.load(output / 'input/7001_TOF.nii.gz')
    mask_img = nib.load(output / 'm1/7001_mask.nii.gz'); mask = np.asarray(mask_img.dataobj) > 0
    label_img = nib.load(output / 'm4/7001_multiclass.nii.gz'); labels = np.asarray(label_img.dataobj)
    nodes = pd.read_csv(output / 'm3/7001_mask_nodes_labeled.csv')
    coords = nodes[['x', 'y', 'z']].to_numpy()
    world = coords @ inp.affine[:3, :3].T + inp.affine[:3, 3]
    pd.DataFrame({'node_id': nodes['node_id'], 'ras_x_mm': world[:, 0], 'ras_y_mm': world[:, 1], 'ras_z_mm': world[:, 2]}).to_csv(output / 'node_world_ras.csv', index=False)
    idx = np.rint(coords).astype(int)
    bounds = ((idx >= 0) & (idx < np.array(mask.shape))).all(axis=1)
    checks = {'same_shapes': inp.shape == mask_img.shape == label_img.shape,
        'same_affines': bool(np.allclose(inp.affine, mask_img.affine, atol=1e-5, rtol=0) and np.allclose(inp.affine, label_img.affine, atol=1e-5, rtol=0)),
        'units_mm': mask_img.header.get_xyzt_units()[0] == label_img.header.get_xyzt_units()[0] == 'mm',
        'binary_mask': set(np.unique(np.asarray(mask_img.dataobj))) <= {0, 1},
        'no_outside_mask_labels': not bool(np.any(labels[~mask] != 0)),
        'integer_supported_ids': bool(np.all(labels == np.rint(labels)) and set(np.unique(labels)) <= {0, *schema.supported_ids}),
        'nonempty_nodes_and_mask': len(nodes) > 0 and bool(mask.any()),
        'all_nodes_in_mask': bool(bounds.all() and np.all(mask[tuple(idx.T)])),
        'finite_node_scores': bool(np.isfinite(nodes['model_score']).all())}
    unique, counts = np.unique(labels[mask], return_counts=True)
    report = {'status': 'passed' if all(checks.values()) else 'failed', 'checks': checks,
        'mask_voxels': int(mask.sum()), 'predicted_positive_voxels': int(((labels > 0) & mask).sum()),
        'nodes': len(nodes), 'label_counts': {str(k): int(n) for k, n in zip(unique, counts)},
        'clinical_accuracy': None, 'scope': 'real MRB TOF -> plans-adapted M1 -> unchanged legacy M2/M3/M4 engineering check',
        'original_trainer_equivalence': None, 'limitations': config['limitations']}
    save(output / 'report.json', report)
    if not all(checks.values()): raise ValueError('Output verification failed')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['probe', 'native', '_m1', '_probe'])
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(); args.config = args.config.resolve()
    config = json.loads(args.config.read_text(encoding='utf-8'))
    out = args.output.resolve()
    if args.mode.startswith('_'):
        m1_worker(config, out, args.mode == '_probe'); return 0
    out.mkdir(parents=True, exist_ok=False)
    (out / 'm1').mkdir()
    save(out / 'parent_process.json', {'pid': os.getpid(), 'started_utc': datetime.now(timezone.utc).isoformat(), 'mode': args.mode})
    old = ROOT / config['legacy_root']; model = old / config['segmentation_model']
    files = [Path(__file__), args.config, ROOT / 'environment/requirements-lock.txt', ROOT / 'configs/labels/legacy41_v1.json',
        model / 'plans.json', model / 'dataset.json', model / config['segmentation_checkpoint'], old / config['gnn_checkpoint'],
        old / config['class_table'], ROOT / 'src/mra/data/extract.py', ROOT / 'src/mra/geometry/space.py',
        *sorted((old / 'scripts').rglob('*.py')),
        *sorted((old / config['gnn_checkpoint']).parent.glob('*.json'))]
    hashes = {str(p.relative_to(ROOT)): sha_file(p) for p in files}
    (out / 'snapshots').mkdir()
    snapshots = {}
    for index, p in enumerate(files):
        if p.suffix in {'.py', '.json', '.txt'}:
            target = out / 'snapshots' / f'{index:03d}_{p.name}'
            shutil.copyfile(p, target); snapshots[str(target.relative_to(out))] = str(p.relative_to(ROOT))
    record = {'command': [sys.executable, *sys.argv], 'recorded_utc': datetime.now(timezone.utc).isoformat(),
        'seed': config['seed'], 'patient_split': None, 'clinical_accuracy': None, 'source_hashes': hashes,
        'snapshot_sources': snapshots, 'stages': []}
    save(out / 'run_manifest.json', record)
    try:
        if args.mode == 'native': prepare_image(config, out)
        command = [sys.executable, str(Path(__file__).resolve()), '_probe' if args.mode == 'probe' else '_m1', '--config', str(args.config.resolve()), '--output', str(out)]
        record['stages'].append(run_stage(command, 'm1', out, config['stage_timeout_seconds']))
        save(out / 'run_manifest.json', record)
        if args.mode == 'probe':
            save(out / 'report.json', {'status': 'passed', 'scope': 'strict architecture and full-plan-patch forward only', 'clinical_accuracy': None}); return 0
        m2 = config['m2']; m3 = config['m3']; m4 = config['m4']
        commands = [
            ('m2', [sys.executable, str(old / 'scripts/core/graph_builder.py'), '--input_file', str(out / 'm1/7001_mask.nii.gz'), '--output_dir', str(out / 'm2'), '--min_object_size', str(m2['min_object_size']), '--center_mode', m2['center_mode']]),
            ('m3', [sys.executable, str(old / 'scripts/gnn/infer_gnn.py'), '--nodes_csv', str(out / 'm2/7001_mask_nodes.csv'), '--edges_csv', str(out / 'm2/7001_mask_edges.csv'), '--model_ckpt', str(old / config['gnn_checkpoint']), '--output_dir', str(out / 'm3'), '--class_table', str(old / config['class_table']), '--structured_decode', m3['structured_decode'], '--topk', str(m3['topk']), '--decode_alpha', str(m3['alpha']), '--decode_iters', str(m3['iters']), '--decode_gate_margin', str(m3['gate_margin']), '--decode_side_min_abs_x_mm', str(m3['side_min_abs_x_mm'])]),
            ('m4', [sys.executable, str(old / 'scripts/core/propagate_labels.py'), '--mask_nii', str(out / 'm1/7001_mask.nii.gz'), '--nodes_labeled_csv', str(out / 'm3/7001_mask_nodes_labeled.csv'), '--edges_csv', str(out / 'm2/7001_mask_edges.csv'), '--output_dir', str(out / 'm4'), *[arg for key, value in m4.items() for arg in ('--'+key, str(value))]])]
        for name, command in commands:
            record['stages'].append(run_stage(command, name, out, config['stage_timeout_seconds']))
            save(out / 'run_manifest.json', record)
        verify_pipeline(config, out)
        record['output_hashes'] = {str(p.relative_to(out)): sha_file(p) for p in sorted(out.rglob('*'))
            if p.is_file() and p.suffix in {'.gz', '.csv', '.json'} and 'snapshots' not in p.parts and p.name != 'run_manifest.json'}
        save(out / 'run_manifest.json', record)
    except Exception as exc:
        save(out / 'failure.json', {'error': str(exc), 'traceback': traceback.format_exc(), 'clinical_accuracy': None})
        print(traceback.format_exc(), flush=True); return 1
    return 0


if __name__ == '__main__': raise SystemExit(main())

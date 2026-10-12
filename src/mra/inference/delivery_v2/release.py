import json
import colorsys
import hashlib
from pathlib import Path
import numpy as np
import nibabel as nib
from mra.data.labels import sha_file
from mra.geometry.space import checked_affine


def validate_output(output, root):
    output = Path(output).resolve()
    for name in ['previous', 'Fudan82_usable', 'Data0713_116']:
        protected = (Path(root)/name).resolve()
        if output == protected or protected in output.parents:
            raise ValueError('Output would modify preserved clinical inputs')
    if output.exists():
        raise FileExistsError('Output already exists; choose a new run folder')
    return output


def load_release(path, root):
    path = Path(path)
    doc = json.loads(path.read_text(encoding='utf-8'))
    if doc['schema_version'] != 1 or doc['variant'] != 'ras-position':
        raise ValueError('Unsupported frozen release')
    for key in ('checkpoint', 'classmap', 'protocol'):
        record = doc[key]
        candidate = Path(root)/record['path']
        if sha_file(candidate) != record['sha256']:
            raise ValueError('Frozen release hash changed: '+key)
    for name, digest in doc['inference_code_hashes'].items():
        if sha_file(Path(root)/name) != digest:
            raise ValueError('Frozen inference implementation changed: '+name)
    return doc


def read_tof(path):
    source = nib.load(path)
    if len(source.shape) != 3 or any(n <= 0 for n in source.shape):
        raise ValueError('A scalar 3D TOF NIfTI is required')
    if source.header.get_xyzt_units()[0] != 'mm' or not (int(source.header['sform_code']) or int(source.header['qform_code'])):
        raise ValueError('Explicit millimetre physical grid required')
    affine = checked_affine(source.affine)
    # An inconsistent qform is ambiguous; small float rounding is allowed.
    if int(source.header['sform_code']) and int(source.header['qform_code']):
        if not np.allclose(source.get_sform(), source.get_qform(), atol=1e-4, rtol=0):
            raise ValueError('Conflicting active qform and sform')
    image = np.asarray(source.dataobj, dtype=np.float32)
    if not np.isfinite(image).all():
        raise ValueError('Nonfinite TOF intensity')
    low, high = np.percentile(image[::7, ::7, ::3], [.5, 99.5])
    if high <= low:
        raise ValueError('Constant/invalid sampled intensity range')
    for k in range(image.shape[2]):
        image[:, :, k] = np.clip((image[:, :, k]-low)/(high-low), 0, 1)
    return source, image, affine, {'low':float(low), 'high':float(high),
                                  'method':'TOF-only sampled0.5/99.5 percentiles; clipped[0,1]'}


def write_scalar(path, data, affine):
    output = nib.Nifti1Image(data, affine)
    output.header.set_xyzt_units('mm')
    output.set_sform(affine, code=1)
    # General affine may contain shear; use sform without a competing qform.
    output.set_qform(None, code=0)
    nib.save(output, path)
    loaded = nib.load(path)
    if not np.array_equal(np.asarray(loaded.dataobj), data) or not np.allclose(loaded.affine, affine, atol=1e-5, rtol=0):
        raise ValueError('NIfTI payload/grid readback failed')


def supplementary_maps(result, classmap, output, affine, vessel_threshold, semantic_threshold):
    output = Path(output)
    labels = np.asarray(nib.load(output/'labels.nii.gz').dataobj)
    mask = labels != classmap['export_background']
    unknown = labels == classmap['export_unknown']
    uncertainty = np.where(mask, 1-result['semantic_confidence'], 0).astype(np.float32)
    write_scalar(output/'uncertainty.nii.gz', uncertainty, affine)
    write_scalar(output/'unknown_mask.nii.gz', unknown.astype(np.uint8), affine)
    known = {c['legacy_id'] for c in classmap['classes']}
    if not set(np.unique(labels)).issubset(known | {0, classmap['export_unknown']}):
        raise ValueError('Labels contain unsupported IDs')
    return {'uncertainty':'Uncalibrated1-max softmax inside predicted vessel; outside vessel0 is excluded, not certain.',
            'unknown_fraction_of_predicted_vessel':float(unknown.sum()/max(1,mask.sum())),
            'unknown_threshold':semantic_threshold, 'vessel_threshold':vessel_threshold,
            'unknown_zero_is_not_certainty':True}


def slicer_assets(output, source, classmap):
    output = Path(output)
    entries = [{'legacy_id':0, 'name':'Background', 'rgb':[0,0,0]}]
    for i, entry in enumerate(classmap['classes']):
        rgb = [int(round(x*255)) for x in colorsys.hsv_to_rgb((i*.61803398875)%1, .7, .95)]
        entries.append(dict(entry, rgb=rgb))
    entries.append({'legacy_id':classmap['export_unknown'], 'name':'Unknown', 'rgb':[160,160,160]})
    text = '# MRA release anatomical labels; original legacy IDs\n'
    text += '\n'.join(f"{e['legacy_id']} {e['name']} {' '.join(map(str,e['rgb']))} {0 if e['legacy_id']==0 else 255}" for e in entries)+'\n'
    (output/'anatomy.ctbl').write_text(text, encoding='utf-8')
    from mra.training.atomic_io import save_json
    label_image = nib.load(output/'labels.nii.gz')
    label_data = np.asarray(label_image.dataobj,dtype=np.uint16)
    save_json(output/'slicer_job.json', {'source':str(Path(source).resolve()), 'output':str(output.resolve()),
                                      'entries':entries, 'expert_review':False,
                                      'label_grid':{'shape':list(label_data.shape),'affine':label_image.affine.tolist(),
                                                    'uint16_c_payload_sha256':hashlib.sha256(label_data.tobytes(order='C')).hexdigest()}})
    template = Path(__file__).with_name('slicer_entry.py').read_text(encoding='utf-8')
    (output/'open_in_slicer.py').write_text(template, encoding='utf-8')

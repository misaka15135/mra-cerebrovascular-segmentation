"""Bind a minimal feasibility-only release without mutating historical scope flags."""
import argparse
from pathlib import Path
from mra.data.training_inputs import load_manifest,save_json
from mra.data.labels import sha_file

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    doc=load_manifest(a.manifest)
    root=Path(doc['root'])
    release={'schema_version':1,'protocol_version':'outcome-v2-engineering-1',
       'manifest':{'path':str(a.manifest.resolve()),'sha256':sha_file(a.manifest)},
       'classmap':doc['classmap'],'frozen_input_bindings':doc['input_bindings'],
       'training_authorized':True,'feasibility_only':True,'patient_independence_verified':False,
       'proxy_reference_expert_verified':False,'primary_radius_mm':.6,'seed':20261011,
       'main_metric':'case-equal reference-curve mm-weighted naming Top1',
       'curve_sampling':'segment midpoint quadrature <=0.3mm step; full affine nearest IJK floor(index+.5)',
       'missed_unknown_background':'wrong, never removed from reference-length denominator',
       'empty_reference':'null, evaluated/null case counts reported',
       'macro_classes':'fixed 40 supported classmap entries; zero-reference-support null, eligible IDs and FP listed',
       'initial_scope':'58 training / 15 validation provisional constraint groups; not certified patient-independent',
       'checkpoint_selection':'validation case-equal curve naming Top1, ties select earlier epoch; pilot loss is a sanity check only',
       'allowed_pilot':'2 development_train cases, fixed patches; validation probe never optimizer input',
       'training_statistics':'training only; per-input intensity normalization uses no labels',
       'not_required_for_pilot':['bootstrap','HD95','ECE','full topology','expert dense labels','historical reproduction'],
       'metrics_implementation_sha256':sha_file(root/'src/mra/evaluation/outcome_metrics.py'),
       'metric_tests':'tests/test_outcome_metrics.py; hand-calculated fixtures passed before release'}
    save_json(a.output,release);print('Engineering-only training protocol frozen:',a.output)

if __name__=='__main__':main()

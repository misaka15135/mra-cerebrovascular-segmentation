"""Corpus version isolation, conservative selection and resume provenance gates."""
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from mra.data.corpus_projection import (build_registry, check_contract, process_case,
    select_members, summarize, validate_success, migrate_history, validate_native_success)
from mra.data.labels import sha_file


class CorpusRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = json.loads((ROOT/'configs/labels/corpus_projection_policy.json').read_text(encoding='utf-8'))

    def row(self,path='a/case.mrb',image='interpTOF.nrrd'):
        return {'source_path':path,'source_group':'a','case_name':'case','format':'mrb','declared_split':'train',
            'assets':[{'path':'Data/'+name,'role':role} for name,role in [(image,'tof_image_candidate'),
                ('TOFSeg.seg.nrrd','vessel_mask_candidate'),('newVesNet.vtk','centerline_candidate'),
                ('newVesNet_Name.mrk.json','semantic_markup_candidate'),('oriVesNet.vtk','centerline_candidate'),
                ('oriVesNet_Name.mrk.json','semantic_markup_candidate')]]}

    def test_versions_not_patients_and_source_basename_not_identity(self):
        registry = build_registry({'rows':[self.row(),self.row('b/case.mrb')]},self.policy)
        self.assertEqual(summarize(registry)['named_pair_versions'],4)
        self.assertIsNone(summarize(registry)['independent_patient_count'])
        a,b=registry['asset_rows']; self.assertNotEqual(a['asset_id'],b['asset_id'])
        self.assertIsNone(a['patient_group']); self.assertEqual(a['human_review_status'],'unreviewed')
        self.assertFalse(a['training_ready']); self.assertEqual(a['selected_members']['model'],'Data/newVesNet.vtk')
        self.assertTrue(all(v['geometry_status']=='pending' for v in a['versions']))

    def test_missing_or_ambiguous_image_is_not_silently_guessed(self):
        row=self.row(); row['assets'].append({'path':'another/TOF.nrrd','role':'tof_image_candidate'})
        selected,_,state=select_members(row,self.policy)
        self.assertIsNone(selected); self.assertEqual(state,'ambiguous_or_missing_image_mask')

    def test_image_override_is_explicit_and_requires_later_mrml_check(self):
        row=self.row(image='TOF_isotropic.nrrd'); row['assets'][0]['role']='other_scene_asset'
        selected,_,state=select_members(row,self.policy)
        self.assertEqual(state,'pending'); self.assertTrue(selected['image_role_override'])
        row['assets'][0]['path']='Data/MNI_T1W.nrrd'
        self.assertIsNone(select_members(row,self.policy)[0])

    def test_unlabelled_image_never_becomes_background_supervision(self):
        row=self.row('a/image.nii.gz'); row.update(format='nifti',assets=[])
        registry=build_registry({'rows':[row]},self.policy)
        self.assertEqual(registry['asset_rows'][0]['status'],'no_semantic_reference')
        self.assertFalse(registry['training_ready']); self.assertIsNone(registry['clinical_accuracy'])

    def test_duplicate_path_and_workspace_escape_rejected(self):
        with self.assertRaises(ValueError): build_registry({'rows':[self.row(),self.row()]},self.policy)
        for path in ['../private/case.mrb','C:/case.mrb','/case.mrb']:
            with self.assertRaises(ValueError): build_registry({'rows':[self.row(path)]},self.policy)

    def test_resume_rejects_changed_policy_or_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder); (out/'snapshots').mkdir(); source=out/'source'; source.write_text('v1')
            (out/'snapshots/policy').write_text('v1')
            (out/'run_manifest.json').write_text(json.dumps({'input_and_source_hashes':{'policy':sha_file(source)}}))
            check_contract(out,{'policy':source})
            source.write_text('v2')
            with self.assertRaises(ValueError): check_contract(out,{'policy':source})
            source.write_text('v1'); (out/'snapshots/policy').write_text('v2')
            with self.assertRaises(ValueError): check_contract(out,{'policy':source})

    def test_accuracy_or_training_ready_in_proxy_report_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder); (out/'run_manifest.json').write_text(json.dumps({'snapshot_hashes':{}}))
            for report in [{'clinical_accuracy':.9},{'clinical_accuracy':None,'training_ready':True},
                    {'clinical_accuracy':None,'training_ready':False,'primary_radius_mm':.6}]:
                (out/'report.json').write_text(json.dumps(report))
                with self.assertRaises(ValueError): validate_success(out,projection=True)

    def test_completed_attempt_cannot_be_overwritten(self):
        row={'status':'proxy_generated_unreviewed'}
        with tempfile.TemporaryDirectory() as folder:
            args=SimpleNamespace(output=Path(folder),root=ROOT)
            with self.assertRaises(ValueError): process_case(row,args,self.policy)


    def prior(self,folder,registry):
        previous=Path(folder)/'prior'; previous.mkdir(); (previous/'snapshots').mkdir()
        (previous/'snapshots/policy').write_text('frozen')
        (previous/'run_manifest.json').write_text(json.dumps({'input_and_source_hashes':{'policy':sha_file(previous/'snapshots/policy')}}))
        path=previous/'registry.json'; path.write_text(json.dumps(registry)); return path

    def native(self):
        policy=json.loads((ROOT/'configs/labels/corpus_projection_policy_v2.json').read_text(encoding='utf-8'))
        return build_registry({'rows':[self.row()]},policy)

    def test_migration_preserves_strict_rejection_without_patient_inference(self):
        prior=build_registry({'rows':[self.row()]},self.policy)
        prior['asset_rows'][0]['status']='geometry_requires_review'
        prior['asset_rows'][0]['versions'][0]['geometry_status']='geometry_requires_review'
        with tempfile.TemporaryDirectory() as folder:
            path=self.prior(folder,prior); original=path.read_bytes(); new=self.native()
            migrate_history(new,path,Path(folder))
            row=new['asset_rows'][0]; self.assertEqual(row['status'],'pending')
            self.assertEqual(row['historical_evidence']['row']['status'],'geometry_requires_review')
            self.assertEqual(row['versions'][0]['historical_states']['geometry_status'],'geometry_requires_review')
            self.assertIsNone(row['patient_group']); self.assertFalse(row['training_ready']); self.assertEqual(path.read_bytes(),original)

    def test_migration_running_locked_or_changed_identity_is_refused(self):
        for mode in ('running','locked','patient','pair','snapshot'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as folder:
                prior=build_registry({'rows':[self.row()]},self.policy)
                if mode=='running': prior['asset_rows'][0]['status']='running'
                if mode=='patient': prior['asset_rows'][0]['patient_group']='guessed'
                if mode=='pair': prior['asset_rows'][0]['selected_members']['model']='Data/oriVesNet.vtk'
                path=self.prior(folder,prior)
                if mode=='locked': (path.parent/'runner.claim').mkdir()
                if mode=='snapshot': (path.parent/'snapshots/policy').write_text('changed')
                with self.assertRaises(ValueError): migrate_history(self.native(),path,Path(folder))

    def test_contract_reference_cannot_be_omitted(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder); (path/'snapshots').mkdir(); source=path/'source'; source.write_text('v2')
            (path/'run_manifest.json').write_text(json.dumps({'input_and_source_hashes':{'policy':sha_file(source),'prior_registry':'frozen'}}))
            with self.assertRaises(ValueError): check_contract(path,{'policy':source})

    def test_native_completed_case_is_not_repeated(self):
        row=self.native()['asset_rows'][0]; row['status']='proxy_generated_unreviewed'
        policy=json.loads((ROOT/'configs/labels/corpus_projection_policy_v2.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError): process_case(row,SimpleNamespace(output=Path(folder),root=ROOT),policy)

    def test_native_missing_masks_or_false_pairing_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            base={'clinical_accuracy':None,'training_ready':False,'primary_radius_mm':None,'human_review_status':'unreviewed',
                'physical_pairing':{'checks':{'anchor_pairing':False,'roundtrip':True,'nonempty_mask':True}},
                'image_transfer':{'source_foreground_centres_outside_target':0}}
            for mask_exported in (False,True):
                report={**base,'binary_mask_exported':mask_exported}
                (p/'report.json').write_text(json.dumps(report))
                (p/'run_manifest.json').write_text(json.dumps({'status':'passed_engineering_unreviewed','report_sha256':sha_file(p/'report.json')}))
                with self.assertRaises(ValueError): validate_native_success(p)


if __name__=='__main__': unittest.main()

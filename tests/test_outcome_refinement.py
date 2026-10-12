import tempfile
import json
import os
import threading
import time
import unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np
import torch
from mra.models.outcome_unet import OutcomeUNet
from mra.models.refinement_v2.position_model import PositionUNet,ras_channels
from mra.inference.outcome_predict import predict_image,load_model
from tools.analyze_outcome_errors import paired_bootstrap,complete_window
from tools.run_outcome_pair import training_commands,control_view
from mra.training.atomic_io import replace_file,save_json


class PositionTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(2)
        self.shape=(5,7,9)
        self.affine=np.array([[0,-2,0,17],[1,0,0,-9],[0,0,3,5],[0,0,0,1]],float)

    def test_rotated_anisotropic_affine(self):
        c=ras_channels(self.shape,self.affine,self.shape,self.affine)
        np.testing.assert_allclose(c[:,0,0,0],[1,-1,-1])
        np.testing.assert_allclose(c[:,-1,-1,-1],[-1,1,1])
        np.testing.assert_allclose(c[:,2,3,4],0)

    def test_equivalent_reindex_and_world_reflection(self):
        original=ras_channels(self.shape,self.affine,self.shape,self.affine)
        flipped=self.affine.copy();flipped[:3,3]+=flipped[:3,0]*(self.shape[0]-1);flipped[:3,0]*=-1
        actual=ras_channels(self.shape,flipped,self.shape,flipped)
        np.testing.assert_allclose(actual,np.flip(original,axis=1),atol=1e-6)
        reflected=np.diag([-1,1,1,1])@self.affine
        actual=ras_channels(self.shape,reflected,self.shape,reflected)
        np.testing.assert_allclose(actual[0],-original[0],atol=1e-6)
        np.testing.assert_allclose(actual[1:],original[1:],atol=1e-6)

    def test_overlap_padding_and_translation(self):
        full=ras_channels(self.shape,self.affine,self.shape,self.affine)
        patch=self.affine.copy();patch[:3,3]+=patch[:3,:3]@np.array([1,2,3])
        actual=ras_channels((3,3,3),patch,self.shape,self.affine)
        np.testing.assert_allclose(actual,full[:,1:4,2:5,3:6],atol=1e-6)
        valid=np.ones((3,3,3),bool);valid[0]=False
        masked=ras_channels((3,3,3),patch,self.shape,self.affine,valid)
        np.testing.assert_equal(masked[:,0],0)
        translated=self.affine.copy();translated[:3,3]+=[111,-90,203]
        np.testing.assert_allclose(ras_channels(self.shape,translated,self.shape,translated),full,atol=1e-6)

    def test_common_initialization_and_position_gradient(self):
        torch.manual_seed(17);baseline=OutcomeUNet(3,4);rng=torch.get_rng_state()
        torch.manual_seed(17);candidate=PositionUNet(3,4)
        self.assertTrue(torch.equal(rng,torch.get_rng_state()))
        for key,value in baseline.state_dict().items():
            compared=candidate.state_dict()[key]
            if key=='e0.layers.0.weight':compared=compared[:,:1]
            self.assertTrue(torch.equal(value,compared),key)
        image=torch.randn(1,1,8,8,8);coordinates=torch.randn(1,3,8,8,8)
        output=candidate(torch.cat((image,coordinates),1))
        np.testing.assert_allclose(output['semantic'].detach(),baseline(image)['semantic'].detach(),atol=2e-6,rtol=1e-5)
        output['semantic'].square().mean().backward()
        self.assertGreater(float(candidate.e0.layers[0].weight.grad[:,1:].abs().sum()),0)

    def test_checkpoint_and_input_only_inference(self):
        model=PositionUNet(3,4).eval();image=np.zeros((9,10,6),np.float32)
        with self.assertRaisesRegex(ValueError,'affine'):
            predict_image(model,image,8,device='cpu')
        expected=predict_image(model,image,8,device='cpu',affine=self.affine)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'checkpoint.pt'
            torch.save({'model_config':{'num_classes':3,'base':4,'variant':'ras-position'},'model':model.state_dict()},path)
            restored,_=load_model(path,'cpu')
            actual=predict_image(restored,image,8,device='cpu',affine=self.affine)
        for key in ('semantic_index','vessel_probability','semantic_confidence'):
            np.testing.assert_array_equal(expected[key],actual[key])


class PairingTests(unittest.TestCase):
    def test_control_history_view_keeps_sources_and_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);prior=root/'prior';run=root/'resumed';prior.mkdir();run.mkdir()
            save_json(prior/'validation-step-10/summary.json',{'complete':True,'case_equal_mean':.2,'cases':[]})
            save_json(run/'validation-step-20/summary.json',{'complete':True,'case_equal_mean':.3,'cases':[]})
            torch.save({'step':10},prior/'best.pt');torch.save({'step':20},run/'best.pt')
            torch.save({'step':20},run/'latest.pt');save_json(run/'run_manifest.json',{'seed':7})
            save_json(run/'summary.json',{'last_step':20,'elapsed_seconds':4})
            old=b'{"step":15}\n';new=b'{"step":16}\n{"step":20}\n'
            (prior/'metrics.jsonl').write_bytes(old);(run/'metrics.jsonl').write_bytes(new)
            config={'max_steps':20,'matched_validation_steps':[10,20],
                    'control_resume':{'step':15,'prior_run':str(prior),'charged_seconds':3}}
            view=control_view(run,root/'view',config)
            self.assertEqual((view/'metrics.jsonl').read_bytes(),old+new)
            self.assertEqual((prior/'metrics.jsonl').read_bytes(),old)
            self.assertEqual(torch.load(view/'best.pt')['step'],20)
            self.assertEqual(json.loads((view/'summary.json').read_text())['elapsed_seconds'],7)
            save_json(prior/'validation-step-10/summary.json',{'complete':True,'case_equal_mean':.4,'cases':[]})
            early=control_view(run,root/'early_view',config)
            self.assertEqual(torch.load(early/'best.pt')['step'],10)

    def test_resume_control_preserves_total_steps_and_wall_charge(self):
        config={'manifest':'m','protocol':'p','cache':'c','owner':'o','seed':7,
                'max_steps':18640,'max_seconds':9000,'validation_interval':3728,
                'control_resume':{'step':9552,'charged_seconds':2737,'checkpoint':'interrupted.pt'}}
        name,cmd=training_commands(config,Path('pair'))[0]
        opts=dict(zip(cmd[2::2],cmd[3::2]))
        self.assertEqual(int(opts['--steps'])+9552,18640)
        self.assertEqual(int(opts['--max-seconds'])+2737,9000)
        self.assertEqual(opts['--resume'],'interrupted.pt')

    def test_fresh_pair_changes_only_variant_and_output(self):
        config={'manifest':'m','protocol':'p','cache':'c','owner':'o','seed':7,
                'max_steps':18640,'max_seconds':9000,'validation_interval':3728}
        commands=training_commands(config,Path('pair'))
        self.assertEqual([name for name,cmd in commands],['control','position'])
        options=[dict(zip(cmd[2::2],cmd[3::2])) for name,cmd in commands]
        for key in ('--variant','--output'):
            self.assertNotEqual(options[0].pop(key),options[1].pop(key))
        self.assertEqual(options[0],options[1])
        self.assertNotIn('--resume',options[0])

    def rows(self,values):
        return [{'case_id':str(i),'constraint_group':str(i//2),'top1':v,'binary':{'dice':.5}}
                for i,v in enumerate(values)]

    def test_paired_group_resampling_and_reordering(self):
        a=self.rows([.2,.3,.4,.5]);b=self.rows([.3,.4,.5,.6])
        result=paired_bootstrap(a,b[::-1],1000,19)
        self.assertEqual(result['constraint_groups'],2)
        np.testing.assert_allclose(result['bootstrap_95_ci'],[.1,.1])
        self.assertEqual(result['wins'],4)

    def test_missing_duplicate_and_changed_group_rejected(self):
        a=self.rows([.2,.3]);b=self.rows([.4,.5])
        with self.assertRaises(ValueError):paired_bootstrap(a,b[:1])
        with self.assertRaises(ValueError):paired_bootstrap(a,[b[0],b[0]])
        b[0]['constraint_group']='other'
        with self.assertRaises(ValueError):paired_bootstrap(a,b)

    def test_partial_epoch_cannot_pass_matched_window(self):
        values={10:{'complete':True,'cases':[{'case_id':'a'},{'case_id':'b'}]},
                20:{'complete':False,'cases':[{'case_id':'a'}]}}
        with self.assertRaises(ValueError):complete_window(values,[10,20],['a','b'])
        values[20]=values[10]
        complete_window(values,[10,20],['a','b'])


class AtomicPublicationTests(unittest.TestCase):
    def busy(self,code=5):
        error=PermissionError('locked');error.winerror=code;return error

    def test_transient_retry_and_no_retry_on_other_errors(self):
        with patch('mra.training.atomic_io.os.replace',side_effect=[self.busy(),None]) as replace:
            replace_file('source','target')
            self.assertEqual(replace.call_count,2)
        with patch('mra.training.atomic_io.os.replace',side_effect=self.busy(112)) as replace:
            with self.assertRaises(OSError):replace_file('source','target')
            self.assertEqual(replace.call_count,1)

    def test_retry_deadline_is_finite(self):
        with patch('mra.training.atomic_io.os.replace',side_effect=self.busy()),patch('mra.training.atomic_io.time.monotonic',side_effect=[0.,3.]):
            with self.assertRaises(OSError):replace_file('source','target',timeout=2.)

    @unittest.skipUnless(os.name=='nt','Windows sharing lock test')
    def test_real_windows_reader_lock_retains_atomic_json(self):
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        kernel.CreateFileW.restype=wintypes.HANDLE
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/'state.json';save_json(target,{'step':1})
            handle=kernel.CreateFileW(str(target),0x80000000,3,None,3,0,None)
            self.assertNotEqual(handle,ctypes.c_void_p(-1).value)
            self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['step'],1)
            def release():
                time.sleep(.08);kernel.CloseHandle(handle)
            thread=threading.Thread(target=release);thread.start()
            try:save_json(target,{'step':2,'完整':True})
            finally:thread.join()
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')),{'step':2,'完整':True})


if __name__=='__main__':unittest.main()

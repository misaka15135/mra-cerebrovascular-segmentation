import unittest
import tempfile
from pathlib import Path
import numpy as np
import torch
import nibabel as nib
from mra.models.outcome_unet import OutcomeUNet
from mra.training.outcome_losses import multitask_loss
from mra.inference.outcome_predict import predict_image,export_prediction,load_model

class OutcomeModel(unittest.TestCase):
    def setUp(self):torch.set_num_threads(2);torch.manual_seed(9)
    def test_shapes_and_ignored_gradient(self):
        model=OutcomeUNet(3,4);out=model(torch.randn(1,1,12,16,20))
        self.assertEqual(out['semantic'].shape,(1,3,12,16,20))
        target=torch.full((1,12,16,20),-100,dtype=torch.long);target[0,3,4,5]=0
        logits=out['semantic'];logits.retain_grad()
        loss,_=multitask_loss(out,torch.zeros(1,1,12,16,20),target,torch.ones(1,1,12,16,20,dtype=torch.bool))
        loss.backward();self.assertEqual(int((logits.grad.abs().sum(1)>0).sum()),1)

    def test_inactive_semantic_head_skips_existing_adamw_state(self):
        model=OutcomeUNet(3,4);optimizer=torch.optim.AdamW(model.parameters(),lr=.01,weight_decay=.1)
        image=torch.randn(1,1,8,8,8);mask=torch.zeros_like(image);valid=torch.ones_like(image,dtype=torch.bool)
        target=torch.zeros((1,8,8,8),dtype=torch.long)
        loss,_=multitask_loss(model(image),mask,target,valid);loss.backward();optimizer.step()
        old=model.semantic_head.weight.detach().clone();old_step=optimizer.state[model.semantic_head.weight]['step'].clone()
        optimizer.zero_grad(set_to_none=True);target.fill_(-100)
        loss,_=multitask_loss(model(image),mask,target,valid);loss.backward();optimizer.step()
        self.assertIsNone(model.semantic_head.weight.grad)
        self.assertTrue(torch.equal(old,model.semantic_head.weight))
        self.assertTrue(torch.equal(old_step,optimizer.state[model.semantic_head.weight]['step']))

    def test_both_tasks_empty_produce_no_step(self):
        model=OutcomeUNet(3,4);image=torch.randn(1,1,8,8,8)
        loss,_=multitask_loss(model(image),torch.zeros_like(image),torch.full((1,8,8,8),-100),torch.zeros_like(image,dtype=torch.bool))
        self.assertIsNone(loss)

    def test_checkpoint_stitching_and_rotated_physical_export(self):
        model=OutcomeUNet(3,4).eval();image=np.ones((9,11,7),np.float32)
        cmap={'classes':[{'legacy_id':1},{'legacy_id':3},{'legacy_id':4}],'export_unknown':65535}
        affine=np.array([[0,-.7,0,10],[.3,0,0,-20],[0,0,1.5,4],[0,0,0,1.]])
        with tempfile.TemporaryDirectory() as d:
            checkpoint=Path(d)/'weights.pt'
            torch.save({'model':model.state_dict(),'model_config':{'num_classes':3,'base':4}},checkpoint)
            restored,_=load_model(checkpoint,'cpu')
            a=predict_image(model,image,8,device='cpu');b=predict_image(restored,image,8,device='cpu')
            np.testing.assert_array_equal(a['semantic_index'],b['semantic_index'])
            self.assertTrue(np.isfinite(a['vessel_probability']).all())
            export_prediction(a,affine,cmap,Path(d)/'output')
            read=nib.load(Path(d)/'output/labels.nii.gz')
            self.assertEqual(read.shape,image.shape);np.testing.assert_allclose(read.affine,affine,atol=1e-5)

if __name__=='__main__':unittest.main()

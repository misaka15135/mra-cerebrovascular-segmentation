import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
import nibabel as nib
import torch
from mra.inference.delivery_v2.release import read_tof,validate_output,load_release,supplementary_maps,slicer_assets
from mra.inference.outcome_predict import predict_image,export_prediction


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(2)
        self.affine=np.array([[0,-2,0,30],[1,0,.1,-11],[0,0,3,8],[0,0,0,1]],float)
        self.cmap={'classes':[{'train_index':0,'legacy_id':1,'name':'ACOMM'}, {'train_index':1,'legacy_id':23,'name':'RA1'}],
                   'export_background':0,'export_unknown':65535}

    def volume(self,p,data,affine=None,units='mm'):
        image=nib.Nifti1Image(data,self.affine if affine is None else affine)
        image.header.set_xyzt_units(units);image.set_sform(image.affine,code=1);image.set_qform(None,code=0)
        nib.save(image,p)

    def test_normalization_and_rotated_sheared_native_grid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'TOF.nii.gz';data=np.arange(9*11*7,dtype=np.float32).reshape(9,11,7)
            self.volume(path,data)
            _,actual,affine,norm=read_tof(path)
            low,high=np.percentile(data[::7,::7,::3],[.5,99.5])
            np.testing.assert_array_equal(actual,np.clip((data-low)/(high-low),0,1))
            np.testing.assert_allclose(affine,self.affine,atol=1e-6)
            self.assertAlmostEqual(norm['low'],low)

    def test_ambiguous_grid_units_and_nonfinite_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'TOF.nii';data=np.arange(512,dtype=np.float32).reshape(8,8,8)
            self.volume(path,data,units='unknown')
            with self.assertRaisesRegex(ValueError,'millimetre'):read_tof(path)
            image=nib.Nifti1Image(data,self.affine);image.header.set_xyzt_units('mm');image.set_sform(self.affine,code=1);image.set_qform(np.eye(4),code=1);nib.save(image,path)
            with self.assertRaisesRegex(ValueError,'Conflicting'):read_tof(path)
            data[3,2,1]=np.nan;self.volume(path,data)
            with self.assertRaisesRegex(ValueError,'Nonfinite'):read_tof(path)

    def test_output_does_not_write_originals_or_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for original in ['previous','Fudan82_usable','Data0713_116']:
                with self.assertRaisesRegex(ValueError,'preserved'):validate_output(root/original/'new',root)
            with self.assertRaises(FileExistsError):validate_output(root,root)

    def test_frozen_hash_failure_precedes_model_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'weight').write_bytes(b'changed')
            doc={'schema_version':1,'variant':'ras-position','checkpoint':{'path':'weight','sha256':'0'*64}}
            path=root/'release.json';path.write_text(json.dumps(doc),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'checkpoint'):load_release(path,root)

    def test_positioned_inference_and_unknown_confidence_exports(self):
        class Toy(torch.nn.Module):
            position_channels=True
            def forward(self,x):
                semantic=torch.stack((x[:,1],-x[:,1]),dim=1)
                return {'vessel':torch.full_like(x[:,:1],4),'semantic':semantic}
        model=Toy().eval();image=np.ones((8,12,8),np.float32)
        with self.assertRaisesRegex(ValueError,'affine'):predict_image(model,image,8,device='cpu')
        result=predict_image(model,image,8,device='cpu',affine=self.affine)
        self.assertNotEqual(result['semantic_index'][0,0,0],result['semantic_index'][0,-1,0])
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'prediction'
            export_prediction(result,self.affine,self.cmap,output,semantic_threshold=.8)
            metadata=supplementary_maps(result,self.cmap,output,self.affine,.5,.8)
            unknown=np.asarray(nib.load(output/'unknown_mask.nii.gz').dataobj)
            labels=np.asarray(nib.load(output/'labels.nii.gz').dataobj)
            uncertainty=np.asarray(nib.load(output/'uncertainty.nii.gz').dataobj)
            np.testing.assert_array_equal(unknown,labels==65535)
            np.testing.assert_allclose(uncertainty,1-result['semantic_confidence'])
            self.assertGreater(metadata['unknown_fraction_of_predicted_vessel'],0)
            slicer_assets(output,Path(tmp)/'input.nii.gz',self.cmap)
            text=(output/'anatomy.ctbl').read_text(encoding='utf-8')
            self.assertIn('23 RA1 ',text);self.assertIn('65535 Unknown ',text)


if __name__=='__main__':unittest.main()

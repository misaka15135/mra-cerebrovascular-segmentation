import unittest
import tempfile
import json
from pathlib import Path
import numpy as np
import nibabel as nib
from mra.data.training_inputs import map_semantics,read_grid_field
from mra.data.patches import crop
from mra.data.labels import sha_file
from mra.geometry.space import apply_affine

class TrainingInputs(unittest.TestCase):
    def test_unknown_conflict_excluded_and_zero_index(self):
        cmap={'classes':[{'legacy_id':1,'train_index':0},{'legacy_id':3,'train_index':1}]}
        target=np.array([1,3,22,1,3,0]);cov=np.ones(6,bool)
        result=map_semantics(target,cov,np.array([0,0,0,1,0,0]),np.array([0,0,0,0,1,0]),cmap)
        np.testing.assert_array_equal(result,[0,1,-100,-100,-100,-100])

    def test_empty_labels_are_ignored(self):
        a=np.zeros((2,3,4),np.uint8)
        self.assertTrue((map_semantics(a,a,a,a,{'classes':[{'legacy_id':1,'train_index':0}]})==-100).all())

    def test_padding_not_valid_supervision(self):
        a=np.arange(27).reshape(3,3,3)
        result,valid=crop(a,[-1,1,1],[3,3,3],-100)
        self.assertEqual(valid.sum(),8)
        self.assertTrue((result[~valid]==-100).all())
        self.assertEqual(result[1,0,0],a[0,1,1])

    def test_nonidentity_affine_and_hash_rejection(self):
        affine=np.array([[0,-.7,0,10],[.3,0,0,-20],[0,0,1.5,4],[0,0,0,1.]])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'field.nii.gz'
            image=nib.Nifti1Image(np.ones((3,4,5),np.uint8),affine);image.header.set_xyzt_units('mm');nib.save(image,p)
            ref={'path':'field.nii.gz','sha256':sha_file(p)}
            grid={'shape':[3,4,5],'ijk_to_world_ras_mm':affine.tolist()}
            self.assertEqual(read_grid_field(root,ref,grid).sum(),60)
            wrong={**grid,'ijk_to_world_ras_mm':np.eye(4).tolist()}
            with self.assertRaises(ValueError):read_grid_field(root,ref,wrong)
            with p.open('ab') as f:f.write(b'changed')
            with self.assertRaises(ValueError):read_grid_field(root,ref,grid)
        np.testing.assert_allclose(apply_affine(affine,[-1,2,3]),[8.6,-20.3,8.5])

if __name__=='__main__':unittest.main()

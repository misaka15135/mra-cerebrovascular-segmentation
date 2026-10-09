"""Independent coordinate oracle and source-mask protection on changed grids."""
from pathlib import Path
import json
import sys
import tempfile
import unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from mra.data.grid_proxy import physical_gate, transfer_proxy, verified_reuse
from mra.data.labels import sha_file
from mra.data.labels import LabelSchema, IGNORE_INDEX
from mra.data.projection import project_curves
from mra.geometry.space import Grid


class GridProxy(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.schema=LabelSchema.load(ROOT/'configs/labels/legacy41_v1.json')

    def projected(self,mask,grid,refs): return project_curves(mask,grid,refs,self.schema,[.3,1.1])

    def test_integer_crop_identity_and_outside_unknown(self):
        mask=np.ones((3,3,3),dtype=bool); a=np.eye(4); a[:3,3]=[1,2,1]
        source=Grid(mask.shape,a); target=Grid((6,7,6),np.eye(4))
        ijk,out,_=self.projected(mask,source,[(source.to_world([[1,1,0],[1,1,2]]),'LA1')])
        dst,converted,r=transfer_proxy(mask,source,target,ijk,out)
        np.testing.assert_array_equal(dst,ijk+[1,2,1]); self.assertEqual(r['target_mask_voxels'],27)
        for x,y in zip(out,converted):
            for key in ('target','coverage','conflict','excluded'): np.testing.assert_array_equal(x[key],y[key])

    def test_noninteger_crop_matches_world_oracle_and_sitk(self):
        import SimpleITK as sitk
        mask=np.ones((3,3,3),dtype=bool); a=np.diag([1.2,.8,1.1,1.]); a[:3,3]=[1.27,1.19,1.33]
        source=Grid(mask.shape,a); target=Grid((7,7,7),np.diag([.7,.6,.8,1.]))
        curve=source.to_world([[1,1,0],[1,1,2]])
        ijk,out,_=self.projected(mask,source,[(curve,'LA1'),(curve,'OTS')])
        dst,converted,_=transfer_proxy(mask,source,target,ijk,out)
        # Independent enumeration in physical coordinates, not scipy call replay.
        expected=[]
        for pos in np.ndindex(target.shape):
            q=np.linalg.solve(a[:3,:3],target.to_world(pos)-a[:3,3]); idx=np.floor(q+.5).astype(int)
            if all(0<=idx[d]<3 for d in range(3)): expected.append(pos)
        np.testing.assert_array_equal(dst,expected)
        src=sitk.GetImageFromArray(mask.astype(np.uint8).transpose(2,1,0)); src.SetSpacing((1.2,.8,1.1)); src.SetOrigin((1.27,1.19,1.33))
        res=sitk.Resample(src,list(target.shape),sitk.Transform(),sitk.sitkNearestNeighbor,
            (0.,0.,0.),(.7,.6,.8),tuple(np.eye(3).ravel()),0,sitk.sitkUInt8)
        oracle=sitk.GetArrayFromImage(res).transpose(2,1,0)>0
        np.testing.assert_array_equal(dst,np.argwhere(oracle))
        self.assertTrue(converted[1]['excluded'].any()); self.assertTrue(converted[1]['conflict'].any())
        self.assertTrue(np.all(converted[1]['target']==IGNORE_INDEX))

    def test_rotation_reflection_and_anisotropy_keep_same_semantics(self):
        mask=np.ones((3,4,3),dtype=bool); source=Grid(mask.shape,np.diag([2.,1.,.5,1.]))
        target=Grid((5,7,5),np.diag([1.,.5,.25,1.]))
        curve=[[1,1,0],[1,1,2]]
        ijk,out,_=self.projected(mask,source,[(source.to_world(curve),'LA1')])
        dst,converted,_=transfer_proxy(mask,source,target,ijk,out)
        t=np.eye(4); t[:3,:3]=[[0,-1,0],[-1,0,0],[0,0,1]]; t[:3,3]=[20,-8,2]
        other=Grid(mask.shape,t@source.affine_ras); rotated=Grid(target.shape,t@target.affine_ras)
        ijk2,out2,_=self.projected(mask,other,[(other.to_world(curve),'LA1')])
        dst2,converted2,_=transfer_proxy(mask,other,rotated,ijk2,out2)
        np.testing.assert_array_equal(dst,dst2)
        for x,y in zip(converted,converted2):
            for key in ('target','coverage','conflict','excluded'): np.testing.assert_array_equal(x[key],y[key])

    def test_partial_curve_outside_veto_survives_conversion(self):
        mask=np.ones((3,3,3),dtype=bool); source=Grid(mask.shape,np.eye(4)); target=Grid((5,5,5),np.diag([.5,.5,.5,1.]))
        refs=[(np.array([[1,1,0],[1,1,2],[5,1,2]]),'LA1'),(np.array([[1,1,0],[1,1,2]]),'RA1')]
        ijk,out,native=self.projected(mask,source,refs); _,converted,_=transfer_proxy(mask,source,target,ijk,out)
        self.assertFalse(native['curves'][0]['retained']); self.assertTrue(converted[0]['excluded'].any())
        self.assertFalse(converted[0]['coverage'].any()); self.assertTrue(np.all(converted[0]['target']==IGNORE_INDEX))

    def test_nearby_disconnected_mask_stays_uncovered(self):
        mask=np.zeros((4,4,3),dtype=bool); mask[:,0,1]=True; mask[:,2,1]=True
        source=Grid(mask.shape,np.eye(4)); target=Grid((7,7,5),np.diag([.5,.5,.5,1.]))
        ijk,out,_=self.projected(mask,source,[(np.array([[0,0,1],[3,0,1]]),'LA1')])
        dst,converted,_=transfer_proxy(mask,source,target,ijk,out)
        self.assertTrue(np.all(converted[1]['target'][dst[:,1]>=3]==IGNORE_INDEX))

    def test_empty_labels_and_empty_mask_never_become_background(self):
        for mask in (np.ones((3,3,3),dtype=bool),np.zeros((3,3,3),dtype=bool)):
            grid=Grid(mask.shape,np.eye(4)); ijk,out,_=self.projected(mask,grid,[])
            _,converted,_=transfer_proxy(mask,grid,grid,ijk,out)
            self.assertTrue(np.all(converted[0]['target']==IGNORE_INDEX)); self.assertFalse(converted[0]['coverage'].any())

    def test_true_physical_failure_and_fov_loss_are_refused(self):
        checks={'anchor_pairing':True,'roundtrip':True,'nonempty_mask':True,'no_crop_loss':False,'supported_curve_points_in_mask':False}
        self.assertTrue(physical_gate(checks)); checks['anchor_pairing']=False; self.assertFalse(physical_gate(checks))
        mask=np.ones((3,3,3),dtype=bool); grid=Grid(mask.shape,np.eye(4)); ijk,out,_=self.projected(mask,grid,[])
        with self.assertRaises(ValueError): transfer_proxy(mask,grid,Grid((2,3,3),np.eye(4)),ijk,out)

    def test_half_voxel_boundary_preserves_exclusion_and_unknown(self):
        mask=np.ones((2,1,1),dtype=bool); source=Grid(mask.shape,np.eye(4))
        a=np.eye(4); a[0,3]=-.5; target=Grid((4,1,1),a)
        ijk=np.argwhere(mask)
        out=[{'radius_mm':.3,'target':np.array([5,IGNORE_INDEX],dtype=np.int16),
            'coverage':np.array([True,False]),'conflict':np.array([False,False]),
            'excluded':np.array([False,True])}]
        dst,converted,_=transfer_proxy(mask,source,target,ijk,out)
        np.testing.assert_array_equal(dst,[[0,0,0],[1,0,0]])
        np.testing.assert_array_equal(converted[0]['target'],[5,IGNORE_INDEX])
        self.assertTrue(converted[0]['excluded'][1])

    def test_invalid_ignore_or_conflict_contract_is_rejected(self):
        mask=np.ones((3,3,3),dtype=bool); grid=Grid(mask.shape,np.eye(4))
        ijk,out,_=self.projected(mask,grid,[])
        out[0]['target'][0]=0
        with self.assertRaises(ValueError): transfer_proxy(mask,grid,grid,ijk,out)
        out[0]['target'][0]=5; out[0]['coverage'][0]=True; out[0]['conflict'][0]=True
        with self.assertRaises(ValueError): transfer_proxy(mask,grid,grid,ijk,out)

    def reused_fixture(self,folder):
        root=Path(folder); prior=root/'proxy'; geo=root/'geometry'; prior.mkdir(); geo.mkdir()
        schema=root/'schema'; schema.write_text('frozen-schema'); policy=root/'policy'; policy.write_text('frozen-projection')
        snapshots={}
        for name,path in [('schema.json',schema),('projection_policy.json',policy)]:
            (prior/name).write_bytes(path.read_bytes()); snapshots[name]=sha_file(path)
        for name in ('report.json','run_manifest.json'): (geo/name).write_text('{}')
        outputs={}
        for p in ('native','image'):
            for r in (0.3,0.6,1.0):
                for k in ('target','coverage','conflict','excluded'):
                    name=f'{p}_radius_{str(r).replace(".","p")}mm_{k}.nii.gz'
                    (prior/name).write_bytes(b'frozen-payload'); outputs[name]=sha_file(prior/name)
        grid=Grid((2,2,2),np.eye(4))
        report={'policy_version':'mra-native-mask-grid-proxy-v1','clinical_accuracy':None,'training_ready':False,
            'primary_radius_mm':None,'human_review_status':'unreviewed','file_hashes':outputs,
            'native_grid':grid.as_dict(),'image_transfer':{'image_grid':grid.as_dict()}}
        (prior/'report.json').write_text(json.dumps(report))
        run={'status':'passed_engineering_unreviewed','bundle_sha256':'bound-source','report_sha256':sha_file(prior/'report.json'),
            'input_hashes':{n:sha_file(geo/n) for n in ('report.json','run_manifest.json')},
            'snapshot_hashes':snapshots,'output_hashes':outputs}
        (prior/'run_manifest.json').write_text(json.dumps(run))
        return prior,geo,schema,policy,grid

    def test_reuse_payload_and_geometry_input_are_bound(self):
        for changed in ('payload','geometry'):
            with self.subTest(changed=changed),tempfile.TemporaryDirectory() as folder:
                prior,geo,schema,policy,grid=self.reused_fixture(folder)
                args=(prior,geo,schema,policy,{'bundle_sha256':'bound-source'},grid,grid)
                _,refs,record=verified_reuse(*args)
                self.assertEqual(len(refs),24); self.assertEqual(record['executed_policy_version'],'mra-native-mask-grid-proxy-v1')
                if changed=='payload': next(prior.glob('*.nii.gz')).write_bytes(b'changed')
                else: (geo/'report.json').write_text('changed')
                with self.assertRaises(ValueError): verified_reuse(*args)

    def test_reuse_cannot_promote_clinical_review_or_drop_input_hashes(self):
        for changed in ('clinical','hash_set'):
            with self.subTest(changed=changed),tempfile.TemporaryDirectory() as folder:
                prior,geo,schema,policy,grid=self.reused_fixture(folder)
                run=json.loads((prior/'run_manifest.json').read_text())
                if changed=='clinical':
                    report=json.loads((prior/'report.json').read_text()); report['training_ready']=True
                    (prior/'report.json').write_text(json.dumps(report)); run['report_sha256']=sha_file(prior/'report.json')
                else: run['input_hashes']={}
                (prior/'run_manifest.json').write_text(json.dumps(run))
                with self.assertRaises(ValueError): verified_reuse(prior,geo,schema,policy,{'bundle_sha256':'bound-source'},grid,grid)


if __name__=='__main__': unittest.main()

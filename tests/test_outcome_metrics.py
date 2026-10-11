import unittest
import numpy as np
from mra.geometry.space import Grid,apply_affine
from mra.evaluation.outcome_metrics import weighted_top1,curve_midpoints,curve_naming,binary_metrics,proxy_metrics,case_mean

class OutcomeMetrics(unittest.TestCase):
    def test_length_denominator_includes_unknown_and_misses(self):
        result=weighted_top1([2,65535,0],[2,2,3],[2.,3.,5.])
        self.assertEqual(result['reference_length_mm'],10)
        self.assertEqual(result['top1'],.2)

    def test_null_not_perfect_empty_reference(self):
        self.assertIsNone(weighted_top1([],[],[])['top1'])
        self.assertIsNone(binary_metrics(np.zeros(3),np.zeros(3))['dice'])
        self.assertIsNone(proxy_metrics(np.zeros(3),np.full(3,-100),2)['macro_dice_supported'])

    def test_nonuniform_curve_integrates_mm(self):
        xyz,w=curve_midpoints([[0,0,0],[.2,0,0],[3.2,0,0]],.3)
        self.assertAlmostEqual(w.sum(),3.2)
        self.assertEqual(len(xyz),11)

    def test_rotated_anisotropic_and_nearby_unconnected(self):
        affine=np.array([[0,-.7,0,10],[.3,0,0,-20],[0,0,1.5,4],[0,0,0,1.]])
        grid=Grid((5,5,5),affine)
        volume=np.zeros(grid.shape,np.uint16);volume[2,:,2]=3;volume[3,:,2]=4
        curve=apply_affine(affine,[[2,1,2],[2,3,2]])
        result=curve_naming(volume,grid,[(curve,3)],.1)
        self.assertEqual(result['top1'],1.)
        self.assertAlmostEqual(result['reference_length_mm'],1.4)

    def test_proxy_ignore_and_class_support(self):
        result=proxy_metrics([0,-100,1,1],[0,0,1,-100],3)
        self.assertEqual(result['accuracy'],2/3)
        self.assertEqual(result['unknown_fraction_on_reference'],1/3)
        self.assertEqual(result['eligible_train_indices'],[0,1])
        self.assertIsNone(result['per_class'][2]['dice'])
        self.assertAlmostEqual(result['macro_dice_supported'],(2/3+1)/2)

    def test_case_weight_differs_from_length_weight(self):
        self.assertEqual(case_mean([{'top1':0.},{'top1':1.},{'top1':None}])['case_equal_mean'],.5)
        self.assertAlmostEqual(weighted_top1([0,1],[1,1],[9,1])['top1'],.1)

if __name__=='__main__':unittest.main()

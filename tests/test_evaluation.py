import copy
import unittest
from mra.evaluation.split_guard import components,propose_partition,validate_partition,validate_derived_samples

class SplitIsolationTests(unittest.TestCase):
    def setUp(self):
        names=['a','b','c','d','e','f','q','alias','test']
        self.scope={'all_checks_passed':True,'engineering_scope_frozen':True,
            'assets':[{'source_path':n,'source_group':'old' if n=='q' else 'dev',
                'declared_split':'test' if n=='test' else None,'state':'proxy_generated_unreviewed'} for n in names],
            'must_link_groups':[{'source_paths':g,'must_same_split':True,'annotation_merge_allowed':False} for g in [['a','b'],['b','c'],['q','alias']]],
            'versions':[{'source_path':n,'model_member':n+'.vtk','markup_member':n+'.json','initial_scope_state':'proxy_unreviewed_pending_WO007_protocol'} for n in names]}
        self.policy={'policy_version':'test','seed':7,'validation_fraction':.25,'quarantined_source_groups':['old'],'development_source_groups':['dev']}
        self.partition=propose_partition(self.scope,self.policy)
    def rejected(self,modify,strict=False):
        p=copy.deepcopy(self.partition);modify(p)
        with self.assertRaises(ValueError):validate_partition(self.scope,p,strict)
    def test_transitive_nonbinary_group(self):
        self.assertEqual(components(['c','a','b','d'],[['c','b'],['b','a']]),[['a','b','c'],['d']])
        self.assertEqual(components(['a','b','c'],[['a','b','c']]),[['a','b','c']])
    def test_order_direction_duplicates_and_self(self):
        self.assertEqual(components(['b','a'],[['a','b'],['b','a'],['a','a']]),[['a','b']])
    def test_unknown_node(self):
        with self.assertRaises(ValueError):components(['a'],[['a','unknown']])
    def test_duplicate_nodes(self):
        with self.assertRaises(ValueError):components(['a','a'],[])
    def test_malformed_edge(self):
        with self.assertRaises(ValueError):components(['a'],[['a']])
    def test_all_assets_and_versions_assigned(self):
        self.assertEqual(len(self.partition['asset_assignments']),9)
        self.assertEqual(len(self.partition['derived_version_assignments']),9)
    def test_transitive_leakage(self):
        self.rejected(lambda p:p['asset_assignments']['c'].update(use='historical_regression'))
    def test_missing_middle_assignment(self):
        self.rejected(lambda p:p['asset_assignments'].pop('b'))
    def test_regression_not_development(self):
        self.rejected(lambda p:p['asset_assignments']['test'].update(use='development_train'))
    def test_quarantine_propagates_to_alias(self):
        self.assertEqual(self.partition['asset_assignments']['alias']['use'],'quarantine_disclosed_cohort')
        self.rejected(lambda p:p['asset_assignments']['alias'].update(use='development_train'))
    def test_annotation_merge_rejected(self):
        self.rejected(lambda p:p['components'][0].update(annotation_merge_allowed=True))
    def test_variant_leakage(self):
        self.rejected(lambda p:p['derived_version_assignments'][0].update(use='historical_regression'))
    def test_duplicate_variant(self):
        self.rejected(lambda p:p['derived_version_assignments'].append(copy.deepcopy(p['derived_version_assignments'][0])))
    def test_missing_variant(self):
        self.rejected(lambda p:p['derived_version_assignments'].pop())
    def test_training_not_released(self):
        self.rejected(lambda p:p.update(training_ready=True))
    def test_unknown_identity_not_patient_count(self):
        self.rejected(lambda p:p.update(independent_patient_count=6))
        self.rejected(lambda p:None,strict=True)
    def test_component_patient_promotion_rejected(self):
        self.rejected(lambda p:p['components'][0].update(patient_identity_verified=True))
    def test_fabricated_accuracy_and_counts_rejected(self):
        self.rejected(lambda p:p.update(clinical_accuracy=.99))
        self.rejected(lambda p:p.update(constraint_components=99))
    def test_order_independent_seed_partition(self):
        s=copy.deepcopy(self.scope);s['assets'].reverse();s['must_link_groups'].reverse()
        self.assertEqual(self.partition['asset_assignments'],propose_partition(s,self.policy)['asset_assignments'])
    def test_invalid_fraction_and_seed(self):
        for k,v in [('validation_fraction',float('nan')),('validation_fraction',0),('validation_fraction',1),('seed',True)]:
            policy={**self.policy,k:v}
            with self.assertRaises(ValueError):propose_partition(self.scope,policy)
    def test_excluded_variant_not_promoted(self):
        s=copy.deepcopy(self.scope);s['versions'][0]['initial_scope_state']='requires_geometry_review_excluded_initial_supervision'
        p=propose_partition(s,self.policy);self.assertFalse(p['derived_version_assignments'][0]['supervision_selected'])
        p['derived_version_assignments'][0]['supervision_selected']=True
        with self.assertRaises(ValueError):validate_partition(s,p)
    def test_augmented_patch_inherits_source(self):
        src=self.partition['asset_assignments']['a'];samples=[{'sample_id':'a-mirror-patch','source_path':'a',**src}]
        self.assertTrue(validate_derived_samples(self.partition,samples))
        samples[0]['use']='historical_regression'
        with self.assertRaises(ValueError):validate_derived_samples(self.partition,samples)
    def test_unknown_and_duplicate_patch(self):
        with self.assertRaises(ValueError):validate_derived_samples(self.partition,[{'sample_id':'x','source_path':'missing'}])
        sample={'sample_id':'x','source_path':'a',**self.partition['asset_assignments']['a']}
        with self.assertRaises(ValueError):validate_derived_samples(self.partition,[sample,sample])

if __name__=='__main__':unittest.main()

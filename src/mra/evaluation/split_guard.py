"""Must-link isolation and explicit provisional engineering partitioning.

Components encode known constraints, not verified patient identities. Historical
regression assets take precedence over any development assignment.
"""
from __future__ import annotations
from collections import Counter
import argparse
import hashlib
import json
import math
from pathlib import Path

USES={'development_train','development_validation','historical_regression',
      'quarantine_disclosed_cohort','engineering_unassigned','excluded_no_supervision'}

def components(nodes, must_link_groups):
    nodes=list(nodes)
    if not nodes or any(not isinstance(n,str) or not n for n in nodes) or len(set(nodes))!=len(nodes):
        raise ValueError('Asset keys must be unique nonempty strings')
    parent={n:n for n in nodes}
    def find(n):
        if not isinstance(n,str) or n not in parent:raise ValueError('Unknown constraint asset')
        while parent[n]!=n:parent[n]=parent[parent[n]];n=parent[n]
        return n
    for group in must_link_groups:
        group=list(group)
        if len(group)<2:raise ValueError('A must-link group needs two or more assets')
        roots=[find(n) for n in group]
        for n in roots[1:]:
            a,b=sorted((find(roots[0]),find(n)));parent[b]=a
    result={}
    for n in sorted(nodes):result.setdefault(find(n),[]).append(n)
    return sorted(result.values())

def component_key(group):
    return hashlib.sha256(json.dumps(sorted(group),ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()

def _scope_groups(scope):
    if scope.get('all_checks_passed') is not True or scope.get('engineering_scope_frozen') is not True:
        raise ValueError('Only verified frozen engineering scopes may be grouped')
    assets=scope['assets'];names=[a['source_path'] for a in assets]
    links=[]
    for link in scope['must_link_groups']:
        if link.get('must_same_split') is not True or link.get('annotation_merge_allowed') is not False:
            raise ValueError('Must-link evidence does not authorize merging annotations')
        links.append(link['source_paths'])
    return {a['source_path']:a for a in assets},components(names,links)

def _required_use(group,assets,policy):
    rows=[assets[n] for n in group]
    if any(a['declared_split']=='test' for a in rows):return 'historical_regression'
    if any(a['source_group'] in policy['quarantined_source_groups'] for a in rows):return 'quarantine_disclosed_cohort'
    if all(a['source_group'] in policy['development_source_groups'] and a['state']=='proxy_generated_unreviewed' for a in rows):return 'development_candidate'
    if all(a['state']!='proxy_generated_unreviewed' for a in rows):return 'excluded_no_supervision'
    return 'engineering_unassigned'

def propose_partition(scope,policy):
    assets,groups=_scope_groups(scope)
    seed=policy['seed'];fraction=policy['validation_fraction']
    if type(seed) is not int or not math.isfinite(fraction) or not 0<fraction<1:
        raise ValueError('Explicit integer seed and finite validation fraction required')
    entries=[];eligible=[]
    for group in groups:
        use=_required_use(group,assets,policy);key=component_key(group)
        entry={'constraint_component_key':key,'source_paths':group,'use':use,
            'patient_group':None,'patient_identity_verified':False,'annotation_merge_allowed':False}
        entries.append(entry)
        if use=='development_candidate':eligible.append(entry)
    if len(eligible)<2:raise ValueError('At least two development constraint components required')
    # Fixed seed hashing is order independent and does not depend on labels,
    # coverage statistics, historical scores, or chosen projection radius.
    eligible.sort(key=lambda e:hashlib.sha256(f"{seed}:{e['constraint_component_key']}".encode('ascii')).hexdigest())
    n_validation=min(len(eligible)-1,max(1,math.ceil(fraction*len(eligible))))
    for i,entry in enumerate(eligible):entry['use']='development_validation' if i<n_validation else 'development_train'
    lookup={n:e for e in entries for n in e['source_paths']}
    derived=[]
    for version in scope['versions']:
        if version['source_path'] not in lookup:raise ValueError('Version references unknown source')
        e=lookup[version['source_path']]
        derived.append({'source_path':version['source_path'],'model_member':version['model_member'],'markup_member':version['markup_member'],
            'use':e['use'],'constraint_component_key':e['constraint_component_key'],
            'supervision_selected':version['initial_scope_state']=='proxy_unreviewed_pending_WO007_protocol',
            'training_ready':False})
    proposal={'schema_version':1,'policy_version':policy['policy_version'],'policy':policy,
        'components':entries,'asset_assignments':{n:{'use':lookup[n]['use'],'constraint_component_key':lookup[n]['constraint_component_key']} for n in sorted(lookup)},
        'derived_version_assignments':derived,'component_counts':dict(Counter(e['use'] for e in entries)),
        'asset_counts':dict(Counter(lookup[n]['use'] for n in lookup)),
        'constraint_components':len(entries),'independent_patient_count':None,'patient_independence_verified':False,
        'clinical_accuracy':None,'training_ready':False,'evaluation_protocol_frozen':False,
        'meaning':'Deterministic provisional engineering allocation. No independent patient/test claim and no training authorization.'}
    validate_partition(scope,proposal)
    return proposal

def validate_partition(scope,partition,require_patient_independence=False):
    assets,groups=_scope_groups(scope);assign=partition['asset_assignments'];policy=partition['policy']
    if set(assign)!=set(assets):raise ValueError('Every asset must occur exactly once')
    proposed=partition['components']
    flat=[n for e in proposed for n in e['source_paths']]
    if len(flat)!=len(assets) or set(flat)!=set(assets):raise ValueError('Duplicate or missing component assets')
    if sorted(sorted(e['source_paths']) for e in proposed)!=groups:raise ValueError('Component closure changed')
    for group in groups:
        key=component_key(group);uses={assign[n]['use'] for n in group}
        if len(uses)!=1 or not uses<=USES:raise ValueError('Same-split constraint or use invalid')
        use=next(iter(uses));required=_required_use(group,assets,policy)
        if required=='development_candidate':
            if use not in {'development_train','development_validation'}:raise ValueError('Development role missing')
        elif use!=required:raise ValueError('Historical/quarantine use changed')
        if any(assign[n]['constraint_component_key']!=key for n in group):raise ValueError('Component key mismatch')
        entry=next(e for e in proposed if e['constraint_component_key']==key)
        if entry['use']!=use or entry.get('annotation_merge_allowed') is not False:raise ValueError('Component record mismatch or annotation merge')
        if entry.get('patient_identity_verified') is not False or entry.get('patient_group') is not None:
            raise ValueError('Component patient identity cannot be inferred')
    expected={(v['source_path'],v['model_member'],v['markup_member']):v for v in scope['versions']}
    if len(expected)!=len(scope['versions']):raise ValueError('Duplicate input version')
    seen=set()
    for v in partition['derived_version_assignments']:
        key=(v['source_path'],v['model_member'],v['markup_member'])
        if key in seen or key not in expected:raise ValueError('Duplicate or unknown derived version')
        seen.add(key)
        if v['use']!=assign[v['source_path']]['use'] or v['constraint_component_key']!=assign[v['source_path']]['constraint_component_key']:
            raise ValueError('Derived version/patch split leakage')
        if v['supervision_selected']!=(expected[key]['initial_scope_state']=='proxy_unreviewed_pending_WO007_protocol') or v['training_ready'] is not False:
            raise ValueError('Excluded supervision promoted')
    if seen!=set(expected):raise ValueError('Missing derived version')
    if partition.get('training_ready') is not False or partition.get('evaluation_protocol_frozen') is not False:
        raise ValueError('Partition proposal cannot release training')
    if partition.get('patient_independence_verified') is not False or partition.get('independent_patient_count') is not None:
        raise ValueError('Constraint components are not patient identities')
    if partition.get('clinical_accuracy') is not None:
        raise ValueError('Partitioning is not an accuracy measurement')
    if (partition['constraint_components']!=len(groups)
        or partition['component_counts']!=dict(Counter(e['use'] for e in proposed))
        or partition['asset_counts']!=dict(Counter(a['use'] for a in assign.values()))):
        raise ValueError('Partition counts disagree with assignments')
    if require_patient_independence:raise ValueError('Patient identities/independence remain unverified')
    return {'known_constraints_satisfied':True,'patient_independence_verified':False,'training_authorized':False}

def validate_derived_samples(partition,samples):
    """Patches, centerlines, augmentations inherit the same source constraint."""
    known=partition['asset_assignments'];seen=set()
    for sample in samples:
        if sample['sample_id'] in seen:raise ValueError('Duplicate derived sample')
        seen.add(sample['sample_id']);source=sample['source_path']
        if source not in known:raise ValueError('Unknown derived source')
        if any(sample[k]!=known[source][k] for k in ('use','constraint_component_key')):
            raise ValueError('Derived sample split leakage')
    return True

def load_partition(scope_path,partition_path,policy_path):
    """Revalidate pinned scope, policy and implementation before consuming it."""
    paths=[Path(scope_path).resolve(),Path(policy_path).resolve(),Path(__file__).resolve()]
    partition=json.loads(Path(partition_path).read_text(encoding='utf-8'))
    bindings=partition['input_bindings']
    if set(bindings)!={str(p) for p in paths} or any(hashlib.sha256(p.read_bytes()).hexdigest()!=bindings[str(p)] for p in paths):
        raise ValueError('Partition input/policy/implementation hash changed')
    scope=json.loads(paths[0].read_text(encoding='utf-8'));policy=json.loads(paths[1].read_text(encoding='utf-8'))
    if partition['policy']!=policy:raise ValueError('Partition policy differs from bound policy')
    validate_partition(scope,partition)
    # The proposal itself must match the deterministic source-bound allocation.
    expected=propose_partition(scope,policy)
    if any(partition.get(k)!=v for k,v in expected.items()):raise ValueError('Partition allocation changed')
    return partition

def main():
    parser=argparse.ArgumentParser()
    for name in ('scope','policy','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();scope=json.loads(args.scope.read_text(encoding='utf-8'));policy=json.loads(args.policy.read_text(encoding='utf-8'))
    args.output.mkdir(parents=True,exist_ok=False)
    proposal=propose_partition(scope,policy)
    proposal['input_bindings']={str(x.resolve()):hashlib.sha256(x.read_bytes()).hexdigest() for x in (args.scope,args.policy,Path(__file__))}
    (args.output/'partition_proposal.json').write_text(json.dumps(proposal,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'components':proposal['constraint_components'],'assets':proposal['asset_counts'],'training_ready':False}))

if __name__=='__main__':main()

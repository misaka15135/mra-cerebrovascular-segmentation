"""Small, explicit engineering metrics; reference coverage never becomes background."""
from __future__ import annotations
import numpy as np
from mra.geometry.space import Grid,sample_nearest

def weighted_top1(predicted,reference,length_mm):
    predicted=np.asarray(predicted);reference=np.asarray(reference);length=np.asarray(length_mm,dtype=float)
    if predicted.shape!=reference.shape or length.shape!=reference.shape:
        raise ValueError('Metric shapes differ')
    if not np.isfinite(length).all() or np.any(length<0):raise ValueError('Invalid mm weights')
    total=float(length.sum());correct=float(length[predicted==reference].sum())
    return {'reference_length_mm':total,'correct_length_mm':correct,'top1':correct/total if total else None}

def curve_midpoints(points,spacing_mm=.3):
    points=np.asarray(points,dtype=float)
    if points.ndim!=2 or points.shape[1]!=3 or len(points)<2 or spacing_mm<=0:
        raise ValueError('Expected polyline and positive physical sampling step')
    xyz=[];weights=[]
    for a,b in zip(points[:-1],points[1:]):
        length=float(np.linalg.norm(b-a))
        if not np.isfinite(length):raise ValueError('Nonfinite reference curve')
        if length==0:continue
        count=int(np.ceil(length/spacing_mm))
        xyz.append(a+((np.arange(count)+.5)/count)[:,None]*(b-a))
        weights.extend([length/count]*count)
    return (np.concatenate(xyz) if xyz else np.empty((0,3))),np.asarray(weights)

def curve_naming(volume,grid,curves,spacing_mm=.3):
    """curves=(world polyline, positive legacy ID); missed/outside/unknown all wrong."""
    predicted=[];reference=[];weights=[]
    for points,legacy_id in curves:
        if legacy_id<=0:raise ValueError('Curve class must be positive legacy ID')
        xyz,w=curve_midpoints(points,spacing_mm)
        labels,valid=sample_nearest(volume,grid,xyz)
        labels[~valid]=0
        predicted.extend(labels);reference.extend([legacy_id]*len(w));weights.extend(w)
    return weighted_top1(predicted,reference,weights)

def binary_metrics(prediction,reference,valid=None):
    prediction=np.asarray(prediction,dtype=bool);reference=np.asarray(reference,dtype=bool)
    if prediction.shape!=reference.shape:raise ValueError('Mask shapes differ')
    valid=np.ones(reference.shape,bool) if valid is None else np.asarray(valid,dtype=bool)
    tp=int((prediction & reference & valid).sum());fp=int((prediction & ~reference & valid).sum())
    fn=int((~prediction & reference & valid).sum())
    return {'tp':tp,'fp':fp,'fn':fn,'dice':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
            'recall':tp/(tp+fn) if tp+fn else None,'precision':tp/(tp+fp) if tp+fp else None}

def proxy_metrics(prediction,reference,num_classes):
    prediction=np.asarray(prediction);reference=np.asarray(reference)
    if prediction.shape!=reference.shape:raise ValueError('Semantic shapes differ')
    valid=(reference>=0)&(reference<num_classes)
    count=int(valid.sum());rows=[]
    for c in range(num_classes):
        support=int(((reference==c)&valid).sum())
        tp=int(((prediction==c)&(reference==c)&valid).sum())
        fp=int(((prediction==c)&(reference!=c)&valid).sum())
        fn=support-tp
        rows.append({'train_index':c,'support':support,'tp':tp,'fp':fp,'fn':fn,
            'dice':2*tp/(2*tp+fp+fn) if support else None})
    eligible=[x['dice'] for x in rows if x['support']]
    return {'reference':'curve-projection proxy; not expert dense truth',
            'covered_voxels':count,'accuracy':float((prediction[valid]==reference[valid]).mean()) if count else None,
            'macro_dice_supported':float(np.mean(eligible)) if eligible else None,
            'eligible_train_indices':[x['train_index'] for x in rows if x['support']],
            'unknown_fraction_on_reference':float((prediction[valid]<0).mean()) if count else None,'per_class':rows}

def case_mean(rows,key='top1'):
    values=[x[key] for x in rows if x.get(key) is not None]
    return {'case_equal_mean':float(np.mean(values)) if values else None,'evaluated_cases':len(values),'null_cases':len(rows)-len(values)}

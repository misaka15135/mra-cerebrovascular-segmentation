"""No zero-gradient placeholder on an inactive head: AdamW must skip it."""
import torch
from torch.nn import functional as F

def multitask_loss(output,mask,semantic,valid):
    valid=valid.bool();sem_valid=semantic!=-100
    metrics={};terms=[]
    if valid.any():
        logits=output['vessel'].float();mask=mask.float()
        bce=F.binary_cross_entropy_with_logits(logits[valid],mask[valid])
        prob=torch.sigmoid(logits);p=prob[valid];t=mask[valid]
        dice=1-(2*(p*t).sum()+1e-6)/(p.sum()+t.sum()+1e-6)
        terms.append(bce+dice);metrics.update(vessel_bce=float(bce.detach()),vessel_soft_dice_loss=float(dice.detach()))
    if sem_valid.any():
        ce=F.cross_entropy(output['semantic'].float(),semantic,ignore_index=-100)
        terms.append(ce);metrics.update(semantic_ce=float(ce.detach()),
            semantic_patch_accuracy=float((output['semantic'].argmax(1)[sem_valid]==semantic[sem_valid]).float().mean().detach()))
    metrics['semantic_voxels']=int(sem_valid.sum());metrics['valid_voxels']=int(valid.sum())
    return (sum(terms) if terms else None),metrics

"""Complete development-only image inference and stored-reference metrics."""
import argparse,json,time
from pathlib import Path
from mra.data.training_inputs import load_manifest
from mra.inference.outcome_predict import load_model
from mra.training.outcome_runner import evaluate_model

def main():
    p=argparse.ArgumentParser()
    for k in ('manifest','checkpoint','cache','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--owner',required=True);p.add_argument('--max-seconds',type=int,default=7200)
    a=p.parse_args();root=Path(__file__).resolve().parents[1]
    lock=json.loads((root/'work_orders/.claims/WO-023/owner.json').read_text(encoding='utf-8'))
    if lock['owner']!=a.owner:raise ValueError('GPU claim mismatch')
    model,_=load_model(a.checkpoint);doc=load_manifest(a.manifest)
    result=evaluate_model(model,doc,a.cache,a.output,deadline=time.monotonic()+a.max_seconds)
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},ensure_ascii=False))

if __name__=='__main__':main()

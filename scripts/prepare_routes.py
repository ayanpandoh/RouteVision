import argparse,json
from routevision.routes.data import prepare
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--raw',required=True);p.add_argument('--out',required=True);p.add_argument('--dataset',required=True);p.add_argument('--hz',type=float,default=10)
 a=p.parse_args();q=prepare(a.raw,a.out,a.dataset,a.hz);print(json.dumps({k:q[k] for k in ['trajectories','labeled_trajectories','games','class_distribution','excluded']},indent=2))

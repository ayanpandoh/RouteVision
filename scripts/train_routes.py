import argparse,json,sys
from routevision.routes.experiment import train_experiment
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--out',default='models/routes');p.add_argument('--epochs',type=int,default=12);p.add_argument('--seed',type=int,default=42);p.add_argument('--external-season')
 a=p.parse_args()
 try:
  r=train_experiment(a.data,a.out,a.epochs,a.seed,a.external_season)
  print(json.dumps({'selected':r['selected'],'counts':r['counts'],'test':r['test']},indent=2))
 except ValueError as e:
  print(json.dumps({'trained':False,'prerequisite':str(e)}));sys.exit(2)

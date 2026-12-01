import json
import numpy as np
import pandas as pd
import pytest
from routevision.routes.data import prepare
from routevision.routes.experiment import grouped_split

def make_raw(tmp_path,year=2025):
 pd.DataFrame([{'gameId':1,'season':2022,'homeTeamAbbr':'A','visitorTeamAbbr':'B'}]).to_csv(tmp_path/'games.csv',index=False)
 pd.DataFrame([{'gameId':1,'playId':2,'possessionTeam':'A'}]).to_csv(tmp_path/'plays.csv',index=False)
 pd.DataFrame([{'nflId':1,'position':'WR'},{'nflId':2,'position':'CB'}]).to_csv(tmp_path/'players.csv',index=False)
 rows=[]
 for f in range(20):
  for n,y in [(1,10),(2,12)]:
   r={'gameId':1,'playId':2,'nflId':n,'frameId':f,'x':30+f*.5,'y':y,'playDirection':'right','club':'A' if n==1 else 'B','event':'ball_snap' if f==2 else 'pass_forward' if f==12 else 'pass_arrived' if f==18 else None}
   if year==2021:r['route']='CROSS' if n==1 else None
   rows.append(r)
 pd.DataFrame(rows).to_csv(tmp_path/('tracking_week_1.csv' if year==2025 else 'week1.csv'),index=False)
 if year==2025:pd.DataFrame([{'gameId':1,'playId':2,'nflId':1,'routeRan':'CROSSING'}]).to_csv(tmp_path/'player_play.csv',index=False)
 return tmp_path

@pytest.mark.parametrize('year',[2021,2025])
def test_observed_schema_join_labels_events_and_pair(tmp_path,year):
 raw=make_raw(tmp_path,year);out=tmp_path/'processed';q=prepare(raw,out,str(year))
 d=pd.read_parquet(out/'trajectories.parquet')
 assert q['labeled_trajectories']==1
 assert d.route_label.unique().tolist()==['CROSS']
 assert d.frame.min()==2 and d.frame.max()==12
 assert d.nearest_defender_yd.eq(2).all()
 assert d.arrival_frame.eq(18).all()
 assert d.time_s.min()==0 and d.time_s.max()==1
 assert d.intended_route_complete.isna().all()

def test_no_label_is_not_invented(tmp_path):
 raw=make_raw(tmp_path,2025);(raw/'player_play.csv').unlink()
 q=prepare(raw,tmp_path/'processed','test')
 assert q['labeled_trajectories']==0
def test_game_split_keeps_all_players_and_plays_together():
 r=[{'gameId':g,'season':2022} for g in range(20) for _ in range(4)]
 tr,va,te=grouped_split(r)
 groups=[{r[i]['gameId'] for i in x} for x in [tr,va,te]]
 assert not groups[0]&groups[1] and not groups[0]&groups[2] and not groups[1]&groups[2]
 with pytest.raises(ValueError):grouped_split(r[:20])

def test_exact_duplicates_removed_but_conflicting_keys_rejected(tmp_path):
 raw=make_raw(tmp_path,2021);p=raw/'week1.csv';d=pd.read_csv(p);pd.concat([d,d.iloc[[0]]]).to_csv(p,index=False)
 q=prepare(raw,tmp_path/'a','test')
 assert q['excluded']['exact_duplicate_tracking_rows_removed']==1
 changed=d.iloc[[0]].copy();changed['x']+=1;pd.concat([d,changed]).to_csv(p,index=False)
 with pytest.raises(ValueError,match='conflicting duplicate'):prepare(raw,tmp_path/'b','test')

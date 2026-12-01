"""Schema-inspected NFL CSV joins and event-bounded canonical trajectories.

2025 route labels come from player_play.routeRan; 2021 from tracking.route.
The official 2017 sample has neither. Unlabeled rows remain unlabeled.
"""
import hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
from .trajectory import normalize,feature_dict
KEY=['gameId','playId','nflId']
TAXONOMY={'GO':'GO','SLANT':'SLANT','OUT':'OUT','IN':'IN','HITCH':'HITCH','CROSS':'CROSS','CROSSING':'CROSS','POST':'POST','CORNER':'CORNER','FLAT':'FLAT','SCREEN':'SCREEN','ANGLE':'ANGLE','WHEEL':'WHEEL'}
SNAP={'ball_snap','snap_direct'}
RELEASE={'pass_forward','pass_shovel'}
ARRIVAL={'pass_arrived','pass_outcome_caught','pass_outcome_incomplete','pass_outcome_interception'}
ELIGIBLE={'WR','TE','RB','HB','FB'}

def inspect_csvs(root):
    return {p.name:{'columns':pd.read_csv(p,nrows=0).columns.tolist(),'bytes':p.stat().st_size} for p in sorted(Path(root).glob('*.csv'))}

def canonical_label(s):
    if pd.isna(s) or not str(s).strip():return None
    label=str(s).strip().upper()
    return TAXONOMY.get(label,label) # Preserve unrecognized observed labels, never guess.

def _event_frame(df,events,after=None):
    mask=df.event.fillna('').isin(events)
    if after is not None:mask&=df.frameId>=after
    return int(df.loc[mask,'frameId'].min()) if mask.any() else None

def prepare(root,out,dataset='unknown',hz=10.):
    root,out=Path(root),Path(out);out.mkdir(parents=True,exist_ok=True)
    schemas=inspect_csvs(root)
    required=['games.csv','plays.csv','players.csv']
    missing=[n for n in required if n not in schemas]
    if missing:raise ValueError('Missing metadata CSVs: '+', '.join(missing))
    games=pd.read_csv(root/'games.csv');plays=pd.read_csv(root/'plays.csv');players=pd.read_csv(root/'players.csv')
    for d,keys in [(games,['gameId']),(plays,['gameId','playId']),(players,['nflId'])]:
        if not set(keys)<=set(d):raise ValueError('Metadata keys absent: '+str(keys))
        if d.duplicated(keys).any():raise ValueError('Duplicate metadata keys: '+str(keys))
    players=players.rename(columns={'PositionAbbr':'position'})
    pp=pd.read_csv(root/'player_play.csv') if (root/'player_play.csv').exists() else None
    if pp is not None:
        if not set(KEY)<=set(pp):raise ValueError('player_play requires actual game/play/player keys')
        if pp.duplicated(KEY).any():raise ValueError('Duplicate player_play keys')
    paths=[p for p in sorted(root.glob('*.csv')) if p.name.startswith(('tracking_','week'))]
    if not paths:raise ValueError('No tracking CSVs found')
    rows=[];quality={'source_schemas':schemas,'raw_rows':0,'missing_values':{},'excluded':{},'direction_inferred_plays':0}
    def reject(why,n=1):quality['excluded'][why]=quality['excluded'].get(why,0)+n
    for file in paths:
        raw=pd.read_csv(file,low_memory=False).rename(columns={'frame.id':'frameId'})
        quality['raw_rows']+=len(raw)
        for c,n in raw.isna().sum().items():quality['missing_values'][c]=quality['missing_values'].get(c,0)+int(n)
        if not set(KEY+['frameId','x','y','event'])<=set(raw):raise ValueError(file.name+': unsupported actual tracking schema')
        exact_duplicates=int(raw.duplicated().sum())
        if exact_duplicates:
            reject('exact_duplicate_tracking_rows_removed',exact_duplicates)
            raw=raw.drop_duplicates()
        if raw.duplicated(KEY+['frameId']).any():raise ValueError(file.name+': conflicting duplicate tracking keys')
        raw=raw.merge(players[['nflId']+(['position'] if 'position'in players else [])],on='nflId',how='left',validate='many_to_one',suffixes=('','_player'))
        if 'position_player'in raw:raw['position']=raw.position.fillna(raw.position_player)
        for (gid,pid),g in raw.groupby(['gameId','playId'],sort=False):
            snap=_event_frame(g,SNAP)
            release=_event_frame(g,RELEASE,snap);arrival=_event_frame(g,ARRIVAL,snap)
            if snap is None:reject('no_snap_event');continue
            play=plays[(plays.gameId==gid)&(plays.playId==pid)]
            game=games[games.gameId==gid]
            if play.empty or game.empty:reject('missing_metadata');continue
            pm,gm=play.iloc[0],game.iloc[0]
            # A passing-play corpus; don't label runs as receiver routes.
            if release is None:reject('no_observed_pass_release');continue
            direction=None;direction_source='unavailable'
            if 'playDirection'in g:
                known=g.playDirection.dropna().unique()
                if len(known)==1 and known[0] in ('left','right'):direction=1 if known[0]=='right' else -1;direction_source='source_playDirection'
            teamcol='club' if 'club'in g else 'team' if 'team'in g else None
            offense=pm.get('possessionTeam')
            if teamcol=='team' and offense is not None:
                offense='home' if offense==gm.get('homeTeamAbbr') else 'away' if offense==gm.get('visitorTeamAbbr') else None
            if direction is None and teamcol and offense:
                gs=g[(g.frameId==snap)&(g[teamcol]==offense)]
                qb=gs[gs.position=='QB'] if 'position'in gs else gs.iloc[0:0]
                line=gs[gs.position.isin(['C','G','T','OT','OG','LT','RT','LG','RG'])] if 'position'in gs else gs.iloc[0:0]
                if len(qb)==1 and len(line)>=3 and abs(line.x.median()-qb.x.iloc[0])>=.5:
                    direction=int(np.sign(line.x.median()-qb.x.iloc[0]));direction_source='inferred_QB_behind_line_unreviewed';quality['direction_inferred_plays']+=1
            season=int(gm.get('season',int(str(gid)[:4])))
            for nid,r in g.dropna(subset=['nflId']).groupby('nflId',sort=False):
                position=r.position.iloc[0] if 'position'in r else None
                if position not in ELIGIBLE:continue
                if teamcol and offense is not None and r[teamcol].iloc[0]!=offense:continue
                if direction is None:reject('unknown_play_direction');continue
                end=min(release,snap+int(round(4.6*hz)))
                r=r[r.frameId.between(snap,end)].sort_values('frameId')
                if len(r)<5:reject('short_trajectory');continue
                label_original=None;alignment=None
                if pp is not None:
                    pr=pp[(pp.gameId==gid)&(pp.playId==pid)&(pp.nflId==nid)]
                    if not pr.empty:
                        if 'routeRan'in pr:label_original=pr.routeRan.iloc[0]
                        for ac in ['receiverAlignment','alignment','pff_passRoute']:
                            if ac in pr:alignment=pr[ac].iloc[0];break
                if label_original is None and 'route'in r:
                    labels=r.route.dropna().unique()
                    if len(labels)>1:reject('conflicting_route_labels');continue
                    if len(labels)==1:label_original=labels[0]
                label=canonical_label(label_original)
                keep=r[['frameId','x','y']].copy()
                if not np.isfinite(keep.to_numpy(float)).all():reject('nonfinite_coordinates');continue
                keep['time_s']=(keep.frameId-snap)/hz
                try:tr=normalize(keep,direction,hz)
                except ValueError:reject('normalization_failed');continue
                feat,_=feature_dict(tr)
                opponents=g[(g.frameId.between(snap,end))&(g[teamcol]!=offense)&g.nflId.notna()] if teamcol and offense else g.iloc[0:0]
                bydef={f:z[['x','y']].to_numpy(float) for f,z in opponents.groupby('frameId')}
                rid=f'{dataset}:{int(gid)}:{int(pid)}:{int(nid)}'
                for rr in keep.itertuples():
                    defs=bydef.get(rr.frameId)
                    proximity=float(np.linalg.norm(defs-np.array([rr.x,rr.y]),axis=1).min()) if defs is not None and len(defs) else None
                    source=r[r.frameId==rr.frameId].iloc[0]
                    rows.append({'route_id':rid,'dataset':dataset,'season':season,'gameId':int(gid),'playId':int(pid),'nflId':int(nid),'position':position,'alignment':None if pd.isna(alignment) else alignment,'route_original':None if pd.isna(label_original) else str(label_original),'route_label':label,'direction':direction,'direction_source':direction_source,'frame':int(rr.frameId),'time_s':float(rr.time_s),'x':float(rr.x),'y':float(rr.y),'speed_yps':None if pd.isna(source.get('s')) else float(source.get('s')),'accel_yps2':None if pd.isna(source.get('a')) else float(source.get('a')),'movement_dir_deg':None if pd.isna(source.get('dir')) else float(source.get('dir')),'nearest_defender_yd':proximity,'event':None if pd.isna(source.event) else source.event,'snap_frame':snap,'release_frame':release,'arrival_frame':arrival,'end_frame':end,'duration_s':feat['duration_s'],'truncated':bool(r.frameId.max()<end),'endpoint_policy':'snap_to_release_or_4.6s','intended_route_complete':None,'source_file':file.name})
    df=pd.DataFrame(rows)
    if df.empty:raise ValueError('No eligible trajectories after quality filters; inspect schema and event tags')
    df.to_parquet(out/'trajectories.parquet',index=False)
    routes=df.drop_duplicates('route_id');counts=routes.route_label.fillna("UNLABELED").value_counts()
    quality.update({'dataset':dataset,'canonical_rows':len(df),'trajectories':len(routes),'labeled_trajectories':int(routes.route_label.notna().sum()),'games':int(df.gameId.nunique()),'seasons':sorted(map(int,df.season.unique())),'class_distribution':{str(k):int(v) for k,v in counts.items()},'observed_label_mapping':{str(k):canonical_label(k) for k in routes.route_original.dropna().unique()},'label_prerequisite':None if routes.route_label.notna().any() else 'No source route labels: supervised training unavailable. Acquire authorized BDB 2025/2021.'})
    (out/'quality.json').write_text(json.dumps(quality,indent=2,allow_nan=False))
    return quality

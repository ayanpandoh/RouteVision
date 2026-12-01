import pytest
import pandas as pd
from routevision.multiview import Project, View, play_time, homography_at, build_project

def view(**kwargs):
    return View.model_validate(dict(id='a',name='A',clip='x.mp4',start=0,end=20,anchors=[{'frame':0,'time':0},{'frame':20,'time':2}],alignment_confirmed=True,**kwargs))
def points():
    return [{'pixel':p,'field':p} for p in [(10,10),(20,10),(20,20),(10,20)]]
def build(vs):return build_project(Project(name='Test',views=vs),lambda *_:pd.DataFrame())
def test_slow_motion_and_no_extrapolation():
    v=view();assert play_time(v,10)==1;assert play_time(v,21) is None
    v.anchors[1].time=1;assert play_time(v,10)==.5

def test_calibration_is_exact_or_explicitly_bounded():
    v=view(calibrations=[{'frame':0,'points':points()},{'frame':10,'points':points()}])
    assert homography_at(v,5) is None
    v.interpolate_calibration=True
    assert homography_at(v,5) is not None
    assert homography_at(v,11) is None
    v.max_calibration_gap=5;assert homography_at(v,5) is None

def test_missing_calibration_and_unconfirmed_alignment_do_not_invent_route():
    v=view(observations=[{'frame':1,'role':'receiver','pixel':[12,12]}])
    assert build([v])['samples']==[]
    v.alignment_confirmed=False
    assert 'confirm' in build([v])['warnings'][0]

def test_pair_separation_and_manual_provenance():
    v=view(observations=[{'frame':10,'role':'receiver','field':[10,10]},{'frame':10,'role':'defender','field':[13,14]}])
    g=build([v]);assert g['separation'][0]['yards']==5
    assert g['separation'][0]['method']=='manual estimate'

def test_no_cross_camera_pair_and_conflicting_positions_retained():
    a=view(observations=[{'frame':10,'role':'receiver','field':[10,10]}])
    b=view(observations=[{'frame':10,'role':'defender','field':[13,14]},{'frame':10,'role':'receiver','field':[30,10]}]);b.id='b'
    g=build([a,b]);assert len(g['separation'])==1;assert g['separation'][0]['view']=='b';assert len(g['conflicts'])==1

def test_invalid_anchor_order_and_nonfinite_rejected():
    with pytest.raises(ValueError):View.model_validate({**view().model_dump(),'anchors':[{'frame':0,'time':1},{'frame':20,'time':0}]})
    with pytest.raises(ValueError):view(observations=[{'frame':1,'role':'receiver','field':[float('nan'),0]}])

def test_manual_correction_overrides_track_observation():
    v=view(calibrations=[{'frame':1,'points':points()}],links=[{'analysis':'tracks','track':3,'role':'receiver','start':0,'end':20}],observations=[{'frame':1,'role':'receiver','pixel':[15,15]}])
    df=pd.DataFrame([dict(frame=1,track_id=3,foot_x=10,foot_y=10)])
    g=build_project(Project(name='Test',views=[v]),lambda *_:df)
    assert g['samples'][0]['x']==15

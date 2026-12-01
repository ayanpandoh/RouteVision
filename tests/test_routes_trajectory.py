import numpy as np
import pandas as pd
import pytest
from routevision.routes.trajectory import normalize,feature_dict,dtw

def path(x,y,t=None):
 return pd.DataFrame({'time_s':np.arange(len(x))*.1 if t is None else t,'x':x,'y':y})
def test_physical_depth_and_side_invariance():
 t=np.arange(21)*.1
 a=normalize(path(30+8*t,10+t),1);b=normalize(path(90-8*t,43.3333333333-t),-1)
 assert np.allclose(a.xy,b.xy,atol=1e-8)
 f,_=feature_dict(a)
 assert f['depth_yd']==16 and f['duration_s']==2
 assert f['peak_speed_yps']==pytest.approx(np.sqrt(65))
def test_long_occlusion_remains_missing_and_does_not_make_velocity():
 p=path([0,1,7,8],[10]*4,[0,.1,.8,.9]);a=normalize(p,1)
 assert not a.mask[2:8].any()
 assert a.mask[-1]
 assert np.max(a.sequence()[:,4])<=10.0001
def test_no_duplicate_or_bad_direction():
 with pytest.raises(ValueError):normalize(path([1,2],[10,10],[0,0]),1)
 with pytest.raises(ValueError):normalize(path([1,2],[10,10]),0)
def test_dtw_repeated_points_same_shape_and_translation_distinct():
 a=np.array([[0,0],[1,0],[2,0]])
 assert dtw(a,np.repeat(a,2,axis=0))==0
 assert dtw(a,a+10)>5

def test_video_sampling_has_equivalent_source_support():
 t=np.arange(61)/29.97
 tr=normalize(path(30+8*t,10+0*t,t),1)
 assert tr.mask.all() and tr.observed.mean()>.95

def test_efficiency_does_not_bridge_missing_span():
 t=np.r_[np.arange(5)*.1,np.arange(8,15)*.1]
 tr=normalize(path(30+8*t,10+0*t,t),1,max_gap_s=.2)
 f,_=feature_dict(tr)
 assert 0<=f['path_efficiency']<=1.000001

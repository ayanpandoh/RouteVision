import pandas as pd
import pytest
from routevision.metrics import receiver_path,route_metrics

def test_long_gap_is_not_partially_filled_or_bridged_in_speed():
 d=pd.DataFrame({'frame':[0,1,2,20,21,22],'track_id':[1]*6,'fx':[0,1,2,100,101,102],'fy':[10]*6})
 p=receiver_path(d,1,max_gap=3)
 assert p.frame.tolist()==[0,1,2,20,21,22]
 m=route_metrics(p,10)
 assert m['duration_s']==pytest.approx(2.2)
 assert m['path_length_yd']==pytest.approx(4)
 assert m['max_speed_yps']==pytest.approx(10)
 assert m['unobserved_gap_frames']==17

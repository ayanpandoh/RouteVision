import numpy as np
import pytest
from routevision.routes.library import RouteLibrary
from tests.test_routes_data import make_raw
from routevision.routes.data import prepare

def test_real_schema_library_keeps_missing_labels_and_source_units(tmp_path):
 raw=make_raw(tmp_path);out=tmp_path/'processed';prepare(raw,out,'test')
 l=RouteLibrary(out/'trajectories.parquet');rs=l.select('CROSS')
 assert len(rs)==1 and l.metadata(rs[0])['depth_yd']==5
 d=l.detail(rs[0])
 assert d['context_metrics']['separation_at_release_yd']==2
 assert d['context_metrics']['separation_at_snap_yd']==2
 assert 'separation_at_arrival_yd' not in d['context_metrics'] # no post-release observations
 assert d['series']['speed'][2][1]==pytest.approx(5)
 assert not l.cohort('CROSS')['available']
 assert not l.cohort('UNLABELED')['available']
 matches=l.nearest(rs[0]['trajectory'],'CROSS')
 assert matches[0]['dtw_distance_yd']==0

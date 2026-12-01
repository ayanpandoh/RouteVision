import numpy as np
from routevision.routes.models import FeatureTemplate,DTWNeighbors,temperature_fit,calibrated,confidence_threshold
from routevision.routes.distance import distance
from routevision.routes.trajectory import dtw

def test_templates_and_dtw_fit_only_supplied_labels():
 X=np.array([[0,0],[.1,0],[10,10],[11,10]]);y=np.array([0,0,1,1])
 m=FeatureTemplate().fit(X,y)
 assert m.predict_proba([[0,0],[10,10]]).argmax(1).tolist()==[0,1]
 paths=[np.array([[0,0],[i,0]],float) for i in [1,2,10,11]]
 m=DTWNeighbors(2).fit(paths,y)
 assert m.predict_proba([paths[0],paths[-1]]).argmax(1).tolist()==[0,1]
def test_compiled_matches_reference_dtw():
 rng=np.random.default_rng(42)
 for n,m in [(5,5),(5,8),(12,7)]:
  a=rng.normal(size=(n,2));b=rng.normal(size=(m,2))
  assert np.isclose(distance(a,b),dtw(a,b))
def test_confidence_rejects_without_validation_support():
 p=np.array([[.9,.1],[.1,.9]]);y=np.array([0,1])
 assert confidence_threshold(p,y)>1
 temp=temperature_fit(p,y);assert .25<=temp<=5
 assert np.allclose(calibrated(p,temp).sum(1),1)

def test_macro_f1_keeps_taxonomy_denominator():
 from routevision.routes.experiment import metrics
 p=np.array([[1.,0.],[1.,0.]])
 r=metrics(np.array([0,0]),p,['A','B'],0)
 assert r['macro_f1']==.5

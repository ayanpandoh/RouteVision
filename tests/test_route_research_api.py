"""Synthetic exact geometry verifies gates, not football evaluation results."""
import numpy as np
import pytest
from fastapi.testclient import TestClient
from tests.test_api import env,AID,calibrate,PX

def test_research_unavailable_before_calibration_review(env):
 c,_=env
 r=c.post('/api/routes/infer',json={'analysis':AID,'track':1,'snap_frame':0,'endpoint_frame':30,'direction':1,'approximate':False})
 assert r.status_code==200 and not r.json()['available']
 assert r.json()['metrics'] is None
 calibrate(c,validate=False)
 r=c.post('/api/routes/infer',json={'analysis':AID,'track':1,'snap_frame':0,'endpoint_frame':30,'direction':1,'approximate':False})
 assert not r.json()['available'] # a perfect fitting residual is not independent validation
 r=c.post('/api/routes/infer',json={'analysis':AID,'track':1,'snap_frame':0,'endpoint_frame':30,'direction':1})
 j=r.json() # default: approximate mode returns numbers, clearly labelled, never as validated
 assert j['available'] and j['calibration_status']=='approximate_unvalidated' and j['warnings'] and j['metrics'] is not None
 assert j['classification'].get('label') in ('UNCERTAIN','UNKNOWN',None) or j['classification'].get('partial_confidence_validated') is False

def test_quality_bound_to_saved_landmarks_and_review_interval(env):
 c,_=env;calibrate(c)
 hold=[{'pixel':[x,y],'field':[20+PX*x,PX*y]} for x,y in [(50,50),(250,50),(250,150)]]
 body={'calibration_frame':0,'start_frame':0,'end_frame':39,'reviewer':'test','notes':'Synthetic exact fixed geometry','independent':True,'holdouts':hold}
 q=c.put(f'/api/analyses/{AID}/calibration-quality',json=body)
 assert q.status_code==200,q.text
 assert q.json()['quality']['gate']['passed']
 r=c.post('/api/routes/infer',json={'analysis':AID,'track':1,'snap_frame':0,'endpoint_frame':30,'direction':1})
 assert r.status_code==200,r.text
 d=r.json();assert d['available'] and d['metrics']['depth_yd']==pytest.approx(18)
 assert d['classification']['label']=='UNKNOWN'
 changed=body|{'end_frame':300};assert c.put(f'/api/analyses/{AID}/calibration-quality',json=changed).status_code==422
 c.put(f'/api/analyses/{AID}/calibration',json={'mode':'fixed','points':[]})
 assert not c.get(f'/api/analyses/{AID}/calibration-quality').json()['available']

def test_projected_holdouts_do_not_become_independent_and_ends_are_reviewed(env):
 c,_=env;calibrate(c)
 hold=[{'pixel':[x,y],'field':[20+PX*x,PX*y],'provenance':'model_projected'} for x,y in [(50,50),(250,50),(250,150)]]
 body={'calibration_frame':0,'start_frame':0,'end_frame':39,'reviewer':'test','notes':'Provenance guard','independent':True,'holdouts':hold}
 q=c.put(f'/api/analyses/{AID}/calibration-quality',json=body)
 assert not q.json()['quality']['gate']['passed']
 assert 'holdout_not_independent' in q.json()['quality']['gate']['reasons']
 for h in hold:h['provenance']='manual'
 body['end_frame']=10
 q=c.put(f'/api/analyses/{AID}/calibration-quality',json=body)
 assert q.json()['quality']['gate']['passed']
 r=c.post('/api/routes/infer',json={'analysis':AID,'track':1,'snap_frame':0,'endpoint_frame':30,'direction':1,'partial':False})
 assert not r.json()['available'] and r.json()['metrics'] is None

def test_malformed_holdouts_are_422_not_server_errors(env):
 c,_=env;calibrate(c)
 b={'calibration_frame':0,'start_frame':0,'end_frame':39,'reviewer':'test','notes':'Must reject malformed evidence','independent':True,'holdouts':[{'pixel':[1,2]}]*3}
 assert c.put(f'/api/analyses/{AID}/calibration-quality',json=b).status_code==422
 b['holdouts']=[{'pixel':[x,y],'field':[20+PX*x,PX*y],'provenance':'synthetic'} for x,y in [(50,50),(250,50),(250,150)]]
 assert c.put(f'/api/analyses/{AID}/calibration-quality',json=b).status_code==422

def test_manual_track_links_merge_fragments(env):
 c,_=env
 before=c.get(f'/api/analyses/{AID}/tracks').json()
 ids={r['id'] if isinstance(r,dict) else r[0] for r in before} if before else set()
 assert len(ids)>=2
 a,b=sorted(ids)[:2]
 r=c.put(f'/api/analyses/{AID}/links',json={'groups':[[a,b]]});assert r.status_code==200 and r.json()['groups']==[[a,b]]
 after=c.get(f'/api/analyses/{AID}/tracks').json()
 ids2={r['id'] if isinstance(r,dict) else r[0] for r in after}
 assert b not in ids2 and a in ids2
 assert c.put(f'/api/analyses/{AID}/links',json={'groups':[[a,b],[b,a+100]]}).status_code>=400

def test_trim_creates_a_shorter_clip(env):
 c,_=env
 src=[x for x in c.get('/api/clips').json() if x['name']=='play.mp4'][0]
 r=c.post('/api/clips/play.mp4/trim',json={'start_s':0.2,'end_s':1.0,'name':'play_cut'})
 assert r.status_code==200,r.text
 j=r.json();assert j['name']=='play_cut.mp4' and 0.5<j['duration_s']<1.1 and j['duration_s']<src['duration_s']
 assert c.post('/api/clips/play.mp4/trim',json={'start_s':1.0,'end_s':0.5}).status_code>=400

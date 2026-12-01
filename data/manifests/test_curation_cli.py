"""Focused safety checks for the manual curation tool; synthetic labels only in tests."""
import copy
import csv
import importlib.util
import json
import tempfile
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('curate_video_benchmark',ROOT/'scripts/curate_video_benchmark.py')
c=importlib.util.module_from_spec(spec); spec.loader.exec_module(c)

def test_real_inventory_is_valid_and_unqualified():
 b=c.load_manifest(); assert c.validate_manifest(b)==[]
 s=c.summary(b); assert s['qualified_clips']==0 and s['identified_video_sources']>=20
 assert s['reviewed_frame_samples']==19

def test_out_of_order_events_are_blocked():
 b=c.load_manifest(); clip=copy.deepcopy(b['clips'][0]); clip['events']={'snap':50,'throw':20,'arrival':10,'end':100}
 assert 'events_not_ordered' in c.qualification_blockers(b,clip)

def test_unknown_rights_never_pass():
 b=c.load_manifest(); assert 'rights_not_cleared' in c.qualification_blockers(b,b['clips'][0])

def test_schema_rejects_missing_required_fields_cleanly():
 b=c.load_manifest(); del b['clips'][0]['source_id']
 assert c.validate_manifest(b)

def test_source_cannot_be_swapped_to_inherit_baker_license():
 b=c.load_manifest(); b['clips'][0]['source_id']='baker-commons'
 assert any('asset source mismatch' in e for e in c.validate_manifest(b))

def test_same_play_cannot_leak_between_splits():
 b=c.load_manifest(); b['clips'][0]['split']='train'; b['clips'][1]['split']='test'
 assert any('split leakage' in e for e in c.validate_manifest(b))

def test_paths_cannot_escape_repository():
 with pytest.raises(ValueError): c.local_path('../outside.mp4')

def test_synthetic_valid_case_and_sparse_trajectory_rejection(tmp_path,monkeypatch):
 # No real clip is assigned these fabricated events, rights or routes.
 monkeypatch.setattr(c,'ROOT',tmp_path)
 video=tmp_path/'fixture.bin'; video.write_bytes(b'unit-test fixture, not footage')
 gt=tmp_path/'manual.csv'
 with gt.open('w',newline='') as f:
  w=csv.writer(f); w.writerow(['frame','x_px','y_px']); w.writerows((n,10+n,20) for n in range(20))
 asset={'id':'asset','source_id':'source','path':'fixture.bin','sha256':c.sha256(video),'width':100,'height':100,'container_frame_count':20}
 source={'id':'source','rights':{'status':'owner_permission','evidence_url':'https://example.org/test-only-permission','reviewed_by':'test','benchmark_use_allowed':True}}
 clip=c.blank_clip('clip','source','asset',0,20); clip['play_type']='pass'
 clip['events']={'snap':0,'throw':5,'arrival':18,'end':19}
 clip['annotation'].update(reviewer='test',reviewed_at='2026-11-30',receiver_id='synthetic',receiver_evidence='fixture',route_label='synthetic',route_evidence='fixture',label_origin='manual_frame_review',trajectory_csv='manual.csv')
 clip['review'].update(reviewed_frames=[0,5,18],continuous_view=True,receiver_visible_snap_to_arrival=True,timing_verified=True)
 clip['calibration'].update(quality='independently_checked',holdout_error_yards=1,valid_frame_interval=[0,20],evidence='test fixture',camera_motion_reviewed=True)
 b={'sources':[source],'assets':[asset],'policy':{'max_holdout_error_yards':2,'max_trajectory_gap_frames':5}}
 assert c.qualification_blockers(b,clip)==[]
 gt.write_text('frame,x_px,y_px\n0,10,20\n19,29,20\n')
 assert 'trajectory_too_sparse' in c.qualification_blockers(b,clip)
 video.write_bytes(b'changed')
 assert 'asset_missing_or_changed' in c.qualification_blockers(b,clip)

def test_cli_refuses_qualification_without_writing(tmp_path):
 import subprocess,sys
 manifest=tmp_path/'manifest.json'; original=c.DEFAULT.read_bytes(); manifest.write_bytes(original)
 result=subprocess.run([sys.executable,str(ROOT/'scripts/curate_video_benchmark.py'),'--manifest',str(manifest),'qualify','obj-replay','--commit'],capture_output=True,text=True)
 assert result.returncode==2
 assert json.loads(result.stdout)['qualified'] is False
 assert manifest.read_bytes()==original

def test_cli_annotation_patch_then_show(tmp_path):
 import subprocess,sys
 manifest=tmp_path/'manifest.json'; manifest.write_bytes(c.DEFAULT.read_bytes())
 patch=tmp_path/'patch.json'; patch.write_text(json.dumps({'review':{'notes':'manual triage only'}}))
 command=[sys.executable,str(ROOT/'scripts/curate_video_benchmark.py'),'--manifest',str(manifest)]
 annotated=subprocess.run(command+['annotate','obj-replay','--input',str(patch)],capture_output=True,text=True)
 assert annotated.returncode==0,annotated.stderr
 result=subprocess.run(command+['show','obj-replay'],capture_output=True,text=True)
 assert result.returncode==0,result.stderr
 assert json.loads(result.stdout)['clip']['review']['notes']=='manual triage only'
 assert 'rights_not_cleared' in json.loads(result.stdout)['qualification_blockers']

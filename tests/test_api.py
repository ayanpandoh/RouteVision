"""API tests on a SYNTHETIC project with known geometry (never reported as results): 2 red + 2 white players run right at 3 px/frame,
the camera is fixed, and pixels map to yards by fx = 20 + 0.2*x, fy = 0.2*y, so every expected number is exact."""
import io
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.jobs import Jobs
from api.main import create_app
from api.workspace import Paths
from routevision import workspace as ws

FPS, N, W_, H_ = 10, 40, 320, 180
RED, WHITE = (40, 40, 200), (235, 235, 235)             # BGR
PX = 0.2                                                  # yards per pixel
# track id -> (team colour, x offset, y offset)
TRACKS = {1: (RED, 20, 100), 2: (RED, 20, 40), 3: (WHITE, 50, 100), 4: (WHITE, 50, 40)}
LANDMARKS = [(10, 20), (300, 20), (300, 170), (10, 170), (160, 90)]


@pytest.fixture
def env(tmp_path):
    p = Paths(videos=tmp_path / "videos", cache=tmp_path / "cache", rois=tmp_path / "rois", results=tmp_path / "results", models=tmp_path / "models",
              manifest=tmp_path / "manifest.json")
    for d in (p.videos, p.cache, p.results):
        d.mkdir()
    video = p.videos / "play.mp4"
    vw = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W_, H_))
    rows = []
    for f in range(N):
        img = np.full((H_, W_, 3), (60, 140, 60), np.uint8)
        for tid, (col, x0, y0) in TRACKS.items():
            x1, y1 = x0 + 3 * f, y0
            x2, y2 = x1 + 16, y1 + 40
            cv2.rectangle(img, (x1, y1), (x2, y2), col, -1)
            rows.append((f, tid, x1, y1, x2, y2, 0.9, (x1 + x2) / 2, y2))
        vw.write(img)
    vw.release()
    csv = p.cache / "tracks_0123456789ab.csv"
    pd.DataFrame(rows, columns=["frame", "track_id", "x1", "y1", "x2", "y2", "conf", "foot_x", "foot_y"]).to_csv(csv, index=False)
    ws.write_analysis_meta(csv, str(video), "w.pt", 640, "byte_default", False)
    return TestClient(create_app(p, dist=None)), p


AID = "tracks_0123456789ab"


def calibrate(client, validate=True):
    pts = [{"frame": 0, "pixel": [x, y], "field": [20 + PX * x, PX * y]} for x, y in LANDMARKS]
    response = client.put(f"/api/analyses/{AID}/calibration", json={"mode": "fixed", "points": pts})
    if validate:
        holds=[{"pixel":[x,y],"field":[20+PX*x,PX*y]} for x,y in [(50,50),(250,50),(250,150)]]
        q=client.put(f"/api/analyses/{AID}/calibration-quality",json={"calibration_frame":0,"start_frame":0,"end_frame":39,"reviewer":"synthetic fixture","notes":"Independent exact geometry, not real evaluation","independent":True,"holdouts":holds})
        assert q.status_code==200 and q.json()["quality"]["gate"]["passed"],q.text
    return response


def test_clips_video_range_and_frame(env):
    c, _ = env
    clips = c.get("/api/clips").json()
    assert clips[0]["name"] == "play.mp4" and clips[0]["frames"] == N and clips[0]["analyses"] == 1 and clips[0]["fps"] == FPS
    r = c.get("/api/clips/play.mp4/video", headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100
    jpg = c.get("/api/clips/play.mp4/frame/5?width=160")
    assert jpg.headers["content-type"] == "image/jpeg" and cv2.imdecode(np.frombuffer(jpg.content, np.uint8), 1).shape[1] == 160
    assert c.get("/api/clips/play.mp4/frame/9999").status_code == 404


def test_rejects_path_traversal_bad_extension_and_unknown_ids(env):
    c, _ = env
    assert c.get("/api/clips/..%2F..%2Fetc%2Fpasswd/video").status_code == 404
    assert c.post("/api/clips", files={"file": ("x.txt", io.BytesIO(b"hi"))}).status_code == 422
    assert c.get("/api/analyses/not-an-id").status_code == 404 and c.get("/api/analyses/tracks_ffffffffffff").status_code == 404


def test_upload_roundtrip(env):
    c, p = env
    r = c.post("/api/clips", files={"file": ("copy.mp4", (p.videos / "play.mp4").open("rb"))})
    assert r.status_code == 200 and r.json()["frames"] == N and {x["name"] for x in c.get("/api/clips").json()} == {"play.mp4", "copy.mp4"}


def test_frames_payload_uncalibrated_has_boxes_but_no_yards(env):
    c, _ = env
    fr = c.get(f"/api/analyses/{AID}/frames").json()
    assert fr["calibrated"] is False and len(fr["frames"]) == N and fr["fps"] == FPS
    row = next(r for r in fr["frames"]["0"] if r[0] == 1)
    assert row[1:5] == [20.0, 100.0, 36.0, 140.0] and row[6] is None


def test_calibration_fit_and_positions_match_known_mapping(env):
    c, _ = env
    assert c.put(f"/api/analyses/{AID}/calibration", json={"mode": "fixed", "points": []}).json()["status"]["fitted"] is False
    st = calibrate(c).json()["status"]
    assert st["fitted"] and st["errors"]["0"]["max"] < 1e-6
    fr = c.get(f"/api/analyses/{AID}/frames").json()
    row = next(r for r in fr["frames"]["10"] if r[0] == 1)          # frame 10: x1=50, foot=(58, 140)
    assert abs(row[6] - (20 + PX * 58)) < 0.02 and abs(row[7] - PX * 140) < 0.02
    assert c.put(f"/api/analyses/{AID}/calibration", json={"mode": "nonsense", "points": []}).status_code == 422


def test_teams_cluster_by_jersey_colour_and_overrides_apply(env):
    c, p = env
    t = {r["id"]: r for r in c.get(f"/api/analyses/{AID}/tracks").json()}
    red, white = t[1]["team"], t[3]["team"]
    assert t[1]["team"] == t[2]["team"] != t[3]["team"] == t[4]["team"] and t[1]["color"] != t[3]["color"]
    # cluster numbering is arbitrary (KMeans), so state which team is offense instead of assuming it
    c.put(f"/api/analyses/{AID}/settings", json={"offense_team": red})
    roles = {r["id"]: r["role"] for r in c.get(f"/api/analyses/{AID}/tracks").json()}
    assert roles[1] == roles[2] == "offense" and roles[3] == roles[4] == "defense"
    c.put(f"/api/analyses/{AID}/teams", json={"overrides": {1: white}})
    t2 = {r["id"]: r for r in c.get(f"/api/analyses/{AID}/tracks").json()}
    assert t2[1]["team"] == white and t2[1]["overridden"] is True and t2[2]["overridden"] is False and t2[1]["auto_team"] == red
    c.put(f"/api/analyses/{AID}/settings", json={"offense_team": white})
    assert {r["id"]: r["role"] for r in c.get(f"/api/analyses/{AID}/tracks").json()}[3] == "offense"


def test_receiver_metrics_are_exact_on_known_geometry(env):
    c, _ = env
    calibrate(c)
    rx = 1
    d = c.get(f"/api/analyses/{AID}/receiver/{rx}").json()
    m = d["metrics"]
    assert abs(m["avg_speed_yps"] - 3 * PX * FPS) < 0.05                       # 3 px/frame * 0.2 yd/px * 10 fps = 6 yd/s
    assert abs(abs(m["route_depth_yd"]) - 3 * PX * (N - 1)) < 0.3 and abs(m["lateral_yd"]) < 0.1
    # nearest opposing player runs 30 px (6 yd) ahead on the same lane
    assert abs(m["min_sep_yd"] - 30 * PX) < 0.3 and len(d["separation"]) == N and len(d["speed"]) == N - 1


def test_receiver_requires_calibration_and_defender_filter_changes_separation(env):
    c, _ = env
    assert c.get(f"/api/analyses/{AID}/receiver/1").status_code == 422
    calibrate(c)
    near = c.get(f"/api/analyses/{AID}/receiver/1?defenders=3").json()["metrics"]["min_sep_yd"]
    far = c.get(f"/api/analyses/{AID}/receiver/1?defenders=4").json()["metrics"]["min_sep_yd"]
    assert far > near + 5                                                        # defender 4 runs 60 px (12 yd) away laterally


def test_exports(env):
    c, _ = env
    assert c.get(f"/api/analyses/{AID}/export/field.csv").status_code == 422     # not calibrated
    calibrate(c)
    assert "fx" in c.get(f"/api/analyses/{AID}/export/field.csv").text.splitlines()[0]
    csv = c.get(f"/api/analyses/{AID}/export/metrics.csv?receivers=1,2").text
    assert csv.splitlines()[0].startswith("receiver") and len(csv.splitlines()) == 3
    v = c.get(f"/api/analyses/{AID}/export/video?f0=2&f1=9&receivers=1")
    assert v.status_code == 200 and v.headers["content-type"] == "video/mp4" and len(v.content) > 1000


def test_roi_roundtrip_and_validation(env):
    c, _ = env
    assert c.get("/api/clips/play.mp4/roi").json() is None
    assert c.put("/api/clips/play.mp4/roi", json={"include": [[0, 0.2], [1, 0.2], [1, 0.9], [0, 0.9]]}).json()["include"][2] == [1, 0.9]
    assert c.put("/api/clips/play.mp4/roi", json={"include": [[0, 0], [2, 0], [1, 1]]}).status_code == 422
    assert c.put("/api/clips/play.mp4/roi", json={"include": None}).json() is None


def test_evaluation_returns_only_what_exists_on_disk(env):
    c, p = env
    e = c.get("/api/evaluation").json()
    assert e["eval"] is None and e["manifest"] is None and e["benchmark"] == [] and e["status"][0]["level"] == "experimental"
    (p.results / "eval.json").write_text(json.dumps({"baseline": {"mAP50": .1}, "finetuned": {"mAP50": .2, "mAP50_95": .1}}))
    e = c.get("/api/evaluation").json()
    assert e["eval"]["finetuned"]["mAP50"] == .2 and e["status"][0]["level"] == "validated" and "leakage" in " ".join(e["limitations"]).lower()


def test_jobs_lifecycle_and_input_validation(env, monkeypatch):
    c, p = env
    import api.jobs as J
    monkeypatch.setattr(J, "run_tracking", lambda *a, **k: p.cache / "tracks_0123456789ab.csv")
    assert c.post("/api/jobs", json={"clip": "play.mp4", "weights": "w.pt", "preset": "nope"}).status_code == 422
    assert c.post("/api/jobs", json={"clip": "missing.mp4", "weights": "w.pt", "preset": "ByteTrack"}).status_code == 404
    assert c.post("/api/jobs", json={"clip": "play.mp4", "weights": "w.pt", "preset": "ByteTrack", "use_roi": True}).status_code == 422   # no region saved
    jid = c.post("/api/jobs", json={"clip": "play.mp4", "weights": "w.pt", "preset": "ByteTrack"}).json()["id"]
    import time
    for _ in range(50):
        j = c.get(f"/api/jobs/{jid}").json()
        if j["state"] in ("done", "error"):
            break
        time.sleep(0.05)
    assert j["state"] == "done" and j["analysis_id"] == AID and c.get("/api/jobs/latest").json()["id"] == jid


def test_job_errors_are_reported_not_swallowed(env, monkeypatch):
    c, p = env
    import api.jobs as J
    def boom(*a, **k): raise RuntimeError("detector exploded")
    monkeypatch.setattr(J, "run_tracking", boom)
    jid = c.post("/api/jobs", json={"clip": "play.mp4", "weights": "w.pt", "preset": "ByteTrack"}).json()["id"]
    import time
    for _ in range(50):
        j = c.get(f"/api/jobs/{jid}").json()
        if j["state"] != "queued" and j["state"] != "running":
            break
        time.sleep(0.05)
    assert j["state"] == "error" and "detector exploded" in j["message"]


def test_route_project_roundtrip_generation_and_publication(env):
    client, _ = env
    body={"name":"Multi view test","views":[{"id":"a","name":"Angle A","clip":"play.mp4","start":0,"end":39,"anchors":[{"frame":0,"time":0},{"frame":39,"time":3.9}],"alignment_confirmed":True,"observations":[{"frame":10,"role":"receiver","field":[10,10]},{"frame":10,"role":"defender","field":[13,14]}]}]}
    assert client.put('/api/route-projects/test',json=body).status_code==200
    assert client.get('/api/route-projects/test').json()['name']==body['name']
    g=client.get('/api/route-projects/test/graphic').json()
    assert g['separation'][0]['yards']==5
    assert client.post('/api/route-projects/test/publish').status_code==200
    assert client.get('/api/welcome-route').json()['name']==body['name']
    body['views'][0]['end']=999
    assert client.put('/api/route-projects/test',json=body).status_code==422
    assert client.get('/api/route-projects/test').json()['views'][0]['end']==39

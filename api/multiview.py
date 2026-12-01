"""Persistent route-builder API. Models are reused through saved track links."""
import json
import re
from pathlib import Path
from fastapi import HTTPException
from routevision.multiview import Project, View, build_project, propagate_calibration
from pydantic import BaseModel, Field

class PropagationRequest(BaseModel):
    view: View
    reference_frame: int = Field(ge=0)
    end_frame: int = Field(ge=0)


def mount_routes(app,W):
    root=W.p.cache/'route_projects'
    def path(pid):
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,60}',pid): raise HTTPException(422,'Invalid project id')
        return root/f'{pid}.json'
    def read(pid):
        p=path(pid)
        if not p.exists():raise HTTPException(404,'Route project not found')
        return Project.model_validate_json(p.read_text())
    def validate(p):
        for v in p.views:
            info=W.info(v.clip)
            if v.end>=info['n_frames']:raise ValueError(f'{v.name}: range exceeds video')
            for c in v.calibrations:
                if not v.start<=c.frame<=v.end:raise ValueError('Calibration outside view')
                for pt in c.points:
                    if not (0<=pt.pixel[0]<=info['width'] and 0<=pt.pixel[1]<=info['height'] and 0<=pt.field[0]<=120 and 0<=pt.field[1]<=53.3334):raise ValueError('Landmark outside image or field')
            for o in v.observations:
                if not v.start<=o.frame<=v.end:raise ValueError('Observation outside view')
                if o.pixel and not (0<=o.pixel[0]<=info['width'] and 0<=o.pixel[1]<=info['height']):raise ValueError('Observation outside image')
    def load(aid,clip):
        if not any(a['id']==aid for a in W.analyses(clip)):raise ValueError('Track analysis does not belong to this angle clip')
        return W.tracks(aid)
    @app.post('/api/route-project-propagation')
    def propagate(body:PropagationRequest):
        validate(Project(name='Propagation',views=[body.view]))
        return propagate_calibration(W.clip_path(body.view.clip),body.view,body.reference_frame,body.end_frame)

    @app.get('/api/route-projects')
    def listing():
        return [{'id':p.stem,'name':json.loads(p.read_text())['name']} for p in sorted(root.glob('*.json'))]
    @app.get('/api/route-projects/{pid}')
    def get(pid:str):return read(pid).model_dump()
    @app.put('/api/route-projects/{pid}')
    def save(pid:str,body:Project):
        target=path(pid);validate(body);build_project(body,load)
        root.mkdir(parents=True,exist_ok=True)
        temp=target.with_suffix('.tmp');temp.write_text(body.model_dump_json(indent=2));temp.replace(target)
        return {'ok':True}
    @app.get('/api/route-projects/{pid}/graphic')
    def graphic(pid:str):return build_project(read(pid),load)
    @app.post('/api/route-projects/{pid}/publish')
    def publish(pid:str):
        p=read(pid);validate(p);g=build_project(p,load)
        if not g['samples']:raise ValueError('No calibrated or manually estimated observations to publish')
        root.mkdir(parents=True,exist_ok=True)
        target=root/'welcome.snapshot'
        tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(g,allow_nan=False));tmp.replace(target)
        return {'ok':True,'samples':len(g['samples'])}
    @app.get('/api/welcome-route')
    def welcome():
        p=root/'welcome.snapshot'
        if not p.exists():raise HTTPException(404,'No route graphic published')
        return json.loads(p.read_text())

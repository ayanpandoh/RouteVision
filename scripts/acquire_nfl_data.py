"""Acquire only official NFL sample or authenticated Kaggle competition files."""
import argparse, hashlib, importlib.util, json, os, sys, urllib.request
from pathlib import Path
SAMPLE_BASE='https://raw.githubusercontent.com/nfl-football-ops/Big-Data-Bowl/master/'
SAMPLE_FILES=['Data/games.csv','Data/plays.csv','Data/players.csv','Data/tracking_gameId_2017090700.csv','schema.md','README.md','faqs.md']

def acquire_sample(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);items=[]
    for name in SAMPLE_FILES:
        p=out/Path(name).name;url=SAMPLE_BASE+name
        if not p.exists():
            with urllib.request.urlopen(url,timeout=90) as r,p.with_suffix(p.suffix+'.part').open('wb') as f:
                while chunk:=r.read(1024*1024):f.write(chunk)
            p.with_suffix(p.suffix+'.part').replace(p)
        items.append({'file':p.name,'source':url,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    manifest={'source':'Official NFL Big Data Bowl one-game 2017 sample','usage':'Published by NFL for trying tracking data; no open redistribution license asserted. See official README, FAQs and competition rules.','route_labels':'Inspect actual schema; do not infer labels from play descriptions.','files':items}
    (out/'provenance.json').write_text(json.dumps(manifest,indent=2));print(json.dumps({'ok':True,'files':items}))
    return 0

def acquire_competition(year,out,files):
    # Never log credential contents or auto-accept competition agreements.
    has_auth=bool(os.getenv('KAGGLE_API_TOKEN') or (os.getenv('KAGGLE_USERNAME') and os.getenv('KAGGLE_KEY')) or (Path.home()/'.kaggle/kaggle.json').exists() or (Path.home()/'.kaggle/access_token').exists())
    if not has_auth:
        print(json.dumps({'ok':False,'status':'credentials_required','competition':f'nfl-big-data-bowl-{year}','prerequisite':'Configure Kaggle API credentials and personally accept competition rules on Kaggle. Then rerun. No rules were accepted automatically.'}));return 2
    from kaggle.api.kaggle_api_extended import KaggleApi
    api=KaggleApi();api.authenticate();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    competition=f'nfl-big-data-bowl-{year}'
    try:
        available=api.competition_list_files(competition).files
        names=[f.name for f in available]
        (out/'available_files.json').write_text(json.dumps(names,indent=2))
        chosen=files or [n for n in names if n in ['games.csv','plays.csv','players.csv','player_play.csv'] or n in (['tracking_week_1.csv'] if year==2025 else ['week1.csv'])]
        if not chosen:
            print(json.dumps({'ok':False,'status':'no_tracking_files_available','competition':competition,'available_files':names,'prerequisite':'The authenticated listing contains no requested CSV files. Inspect the official competition data page; do not substitute an unlicensed mirror.'}));return 2
        for name in chosen:
            if name not in names:raise ValueError('Requested file absent from actual competition listing')
            api.competition_download_file(competition,name,path=str(out),quiet=True)
        import zipfile
        for z in out.glob('*.zip'):
            with zipfile.ZipFile(z) as archive:
                for member in archive.infolist():
                    dest=(out/member.filename).resolve()
                    if not dest.is_relative_to(out.resolve()):raise ValueError('Unsafe archive member')
                archive.extractall(out)
        (out/'provenance.json').write_text(json.dumps({'competition':competition,'source':f'https://www.kaggle.com/competitions/{competition}/data','files':chosen,'usage':'Subject to accepted competition rules; no redistribution permission implied.'},indent=2))
        print(json.dumps({'ok':True,'competition':competition,'files':chosen}));return 0
    except Exception as e:
        print(json.dumps({'ok':False,'status':'acquisition_failed','error_type':type(e).__name__,'http_status':getattr(getattr(e,'response',None),'status_code',None),'rules_required':any(t in (str(e)+' '+str(getattr(getattr(e,'response',None),'text',''))).lower() for t in ['accept','rules','consent']),'prerequisite':'Check credentials and accepted competition rules in your Kaggle account. No access controls are bypassed.'}));return 2
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',choices=['official-sample','2025','2021'],required=True);p.add_argument('--out');p.add_argument('--file',action='append')
    a=p.parse_args();sys.exit(acquire_sample(a.out or 'data/raw/nfl/official-2017') if a.source=='official-sample' else acquire_competition(int(a.source),a.out or f'data/raw/nfl/bdb{a.source}',a.file))

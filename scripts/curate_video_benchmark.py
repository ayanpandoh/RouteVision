#!/usr/bin/env python3
"""Local-only benchmark curation. No network requests or automatic labels.

Frame indexes are zero based in the local asset; interval ends are exclusive.
Run --help for the manual review workflow. Qualification never changes rights.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "data/manifests/video_benchmark.json"
SCHEMA = ROOT / "data/manifests/video_benchmark.schema.json"


def load_manifest(path=DEFAULT):
    return json.loads(Path(path).read_text())


def local_path(value):
    p = (ROOT / value).resolve()
    if not p.is_relative_to(ROOT):
        raise ValueError("asset/evidence path must stay within the repository")
    return p


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def probe(path):
    import cv2
    path = local_path(path)
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"cannot decode {path}")
    try:
        n, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
        if n < 1 or not math.isfinite(fps) or fps <= 0:
            raise ValueError("invalid container frame count or frame rate")
        return {"path": str(path.relative_to(ROOT)), "sha256": sha256(path),
                "bytes": path.stat().st_size, "container_frame_count": n,
                "fps": fps, "width": int(cap.get(3)), "height": int(cap.get(4)),
                "duration_seconds_estimate": n / fps,
                "timing_basis": "container_fps_not_verified_wall_clock"}
    finally:
        cap.release()


def validate_manifest(bundle):
    import jsonschema
    errors = [f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
              for e in jsonschema.Draft202012Validator(load_manifest(SCHEMA)).iter_errors(bundle)]
    if errors:
        return errors
    for key in ("sources", "clips", "assets"):
        ids = [x["id"] for x in bundle.get(key, []) if "id" in x]
        if len(ids) != len(set(ids)):
            errors.append(f"duplicate {key} IDs")
    sources = {s.get("id") for s in bundle.get("sources", [])}
    assets = {a.get("id"): a for a in bundle.get("assets", [])}
    groups = {}
    for a in assets.values():
        if a['source_id'] not in sources:
            errors.append(f"{a['id']}: missing source")
    for c in bundle.get("clips", []):
        if c.get("source_id") not in sources:
            errors.append(f"{c.get('id')}: missing source")
        if c.get("asset_id") not in assets:
            errors.append(f"{c.get('id')}: missing asset")
        else:
            if c['source_id'] != assets[c['asset_id']]['source_id']:
                errors.append(f"{c['id']}: asset source mismatch")
            end = c.get("end_frame_exclusive")
            if isinstance(end, int) and end > assets[c["asset_id"]]["container_frame_count"]:
                errors.append(f"{c.get('id')}: interval exceeds asset")
            if c['split'] != 'unassigned':
                for group in (c['split_group'], assets[c['asset_id']]['sha256']):
                    if group in groups and groups[group] != c['split']:
                        errors.append(f"{c['id']}: split leakage in {group}")
                    groups[group] = c['split']
        if c.get("start_frame", 0) >= c.get("end_frame_exclusive", 0):
            errors.append(f"{c.get('id')}: empty/reversed interval")
        if any(not c['start_frame'] <= f < c['end_frame_exclusive'] for f in c['review']['reviewed_frames']):
            errors.append(f"{c['id']}: reviewed frame outside clip")
        if c.get("status") == "qualified":
            errors += [f"{c['id']}: {b}" for b in qualification_blockers(bundle, c)]
    return errors


def qualification_blockers(bundle, clip):
    """Fail closed. Declarative reviewer decisions remain auditable human claims."""
    blocks = []
    source = next((s for s in bundle["sources"] if s["id"] == clip["source_id"]), {})
    rights = source.get("rights", {})
    if rights.get("status") not in ("verified_license", "owner_permission"):
        blocks.append("rights_not_cleared")
    if not rights.get("evidence_url") or not rights.get("reviewed_by"):
        blocks.append("rights_evidence_missing")
    if not rights.get("benchmark_use_allowed"):
        blocks.append("benchmark_use_not_authorized")
    asset = next((a for a in bundle["assets"] if a["id"] == clip["asset_id"]), {})
    try:
        path = local_path(asset["path"])
        if not path.is_file() or sha256(path) != asset["sha256"]:
            blocks.append("asset_missing_or_changed")
    except (KeyError, ValueError, OSError):
        blocks.append("asset_missing_or_changed")
    start, end = clip["start_frame"], clip["end_frame_exclusive"]
    events = clip.get("events", {})
    frames = [events.get(k) for k in ("snap", "throw", "arrival", "end")]
    if any(type(f) is not int for f in frames):
        blocks.append("events_incomplete")
    elif frames != sorted(frames):
        blocks.append("events_not_ordered")
    elif not all(start <= f < end for f in frames):
        blocks.append("event_outside_clip")
    annotation = clip.get("annotation", {})
    if not annotation.get("reviewer") or not annotation.get("reviewed_at"):
        blocks.append("annotation_provenance_missing")
    if not annotation.get("receiver_id") or not annotation.get("receiver_evidence"):
        blocks.append("receiver_unverified")
    if not annotation.get("route_label") or not annotation.get("route_evidence"):
        blocks.append("route_unverified")
    if annotation.get("label_origin") != "manual_frame_review":
        blocks.append("labels_not_manually_reviewed")
    if clip.get("play_type") != "pass":
        blocks.append("not_a_pass_play")
    review = clip.get("review", {})
    for k in ("continuous_view", "receiver_visible_snap_to_arrival", "timing_verified"):
        if review.get(k) is not True:
            blocks.append(k + "_unverified")
    if not review.get("reviewed_frames"):
        blocks.append("no_frames_reviewed")
    # Ground truth must contain actual reviewed image coordinates, not detector output.
    try:
        gt = local_path(annotation["trajectory_csv"])
        with gt.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        ff = [int(r["frame"]) for r in rows]
        if len(ff) < 2 or ff != sorted(set(ff)) or not all(start <= f < end for f in ff):
            raise ValueError("trajectory frame range/order")
        if not all(math.isfinite(float(r[k])) for r in rows for k in ("x_px", "y_px")):
            raise ValueError("non-finite coordinates")
        if not all(0 <= float(r['x_px']) < asset['width'] and
                   0 <= float(r['y_px']) < asset['height'] for r in rows):
            raise ValueError("image coordinates outside asset")
        if type(frames[0]) is int and (ff[0] > frames[0] or ff[-1] < frames[2]):
            blocks.append("trajectory_does_not_cover_events")
        if len(ff) > 1 and max(b-a for a,b in zip(ff, ff[1:])) > bundle['policy']['max_trajectory_gap_frames']:
            blocks.append("trajectory_too_sparse")
    except (KeyError, OSError, ValueError, TypeError):
        blocks.append("manual_trajectory_missing_or_invalid")
    calibration = clip.get("calibration", {})
    if calibration.get("quality") != "independently_checked":
        blocks.append("calibration_not_independently_checked")
    error = calibration.get("holdout_error_yards")
    if type(error) not in (float, int) or not math.isfinite(error) or not 0 <= error <= bundle['policy']['max_holdout_error_yards']:
        blocks.append("calibration_holdout_error_missing_or_excessive")
    interval = calibration.get("valid_frame_interval")
    if not isinstance(interval, list) or len(interval) != 2 or interval[0] > start or interval[1] < end:
        blocks.append("calibration_does_not_cover_clip")
    if not calibration.get("evidence") or not calibration.get("camera_motion_reviewed"):
        blocks.append("calibration_evidence_missing")
    return blocks


def summary(bundle):
    clips = bundle["clips"]
    return {"source_records": len(bundle["sources"]),
            "identified_video_sources": sum(s["kind"] == "video" and s["verification"] in
                ("official_page", "official_index_only", "publisher_metadata", "local_sidecar") for s in bundle["sources"]),
            "local_assets": len(bundle["assets"]),
            "unique_local_assets_by_sha256": len({a["sha256"] for a in bundle["assets"]}),
            "reviewed_clips": sum(bool(c['review']['reviewed_frames']) for c in clips),
            "reviewed_frame_samples": sum(len(c['review']['reviewed_frames']) for c in clips),
            "annotated_clips": sum(bool(c['annotation']['route_label']) for c in clips),
            "qualified_clips": sum(c['status'] == 'qualified' and not qualification_blockers(bundle,c) for c in clips),
            "clip_status_counts": dict(Counter(c['status'] for c in clips))}


def write_manifest(path, bundle):
    errors = validate_manifest(bundle)
    if errors:
        raise ValueError("; ".join(errors))
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(bundle, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def blank_clip(clip_id, source_id, asset_id, start, end):
    return {"id": clip_id, "source_id": source_id, "asset_id": asset_id,
            "start_frame": start, "end_frame_exclusive": end,
            "play_type": "unknown", "status": "needs_annotation",
            "split_group": source_id, "split": "unassigned", "events": {},
            "annotation": {"reviewer": None, "reviewed_at": None, "receiver_id": None,
                "receiver_evidence": None, "route_label": None, "route_evidence": None,
                "label_origin": None, "trajectory_csv": None},
            "review": {"reviewed_frames": [], "continuous_view": None,
                "receiver_visible_snap_to_arrival": None, "timing_verified": None, "notes": ""},
            "calibration": {"quality": "unreviewed", "holdout_error_yards": None,
                "valid_frame_interval": None, "evidence": None, "camera_motion_reviewed": False}}


def contact_sheet(asset, frames, output):
    import cv2
    cap = cv2.VideoCapture(str(local_path(asset['path'])))
    tiles, reviewed = [], []
    try:
        for f in frames:
            if not 0 <= f < asset['container_frame_count']:
                raise ValueError("sample frame outside asset")
            cap.set(cv2.CAP_PROP_POS_FRAMES, f)
            ok, im = cap.read()
            if not ok:
                continue
            im = cv2.resize(im, (480, 270))
            cv2.putText(im, f"frame {f}", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, .65, (0,255,255), 2)
            tiles.append(im); reviewed.append(f)
    finally:
        cap.release()
    if not tiles or not cv2.imwrite(str(output), cv2.hconcat(tiles)):
        raise ValueError("no readable frames or could not write contact sheet")
    return {"sampled_frames": reviewed, "failed_frames": sorted(set(frames)-set(reviewed)),
            "output": str(output), "note": "Extraction is not human frame review."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=DEFAULT)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('summary', 'validate'):
        sub.add_parser(name)
    p = sub.add_parser('list'); p.add_argument('--kind', choices=['sources','clips'], default='clips')
    p = sub.add_parser('show'); p.add_argument('clip_id')
    p = sub.add_parser('probe'); p.add_argument('path')
    p = sub.add_parser('template'); p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('add'); p.add_argument('--id', required=True); p.add_argument('--source',required=True)
    p.add_argument('--path',required=True); p.add_argument('--start',type=int,default=0); p.add_argument('--end',type=int)
    p = sub.add_parser('annotate'); p.add_argument('clip_id'); p.add_argument('--input', type=Path,required=True)
    p = sub.add_parser('qualify'); p.add_argument('clip_id'); p.add_argument('--commit',action='store_true')
    p = sub.add_parser('frames'); p.add_argument('clip_id'); p.add_argument('--frames',type=int,nargs='+',required=True)
    p.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    try:
        if args.command == 'probe':
            result = probe(args.path)
        elif args.command == 'template':
            result = blank_clip('new-clip','source-id','asset-id',0,1)
            for key in ('id','source_id','asset_id','start_frame','end_frame_exclusive','status'):
                result.pop(key)
            args.output.write_text(json.dumps(result,indent=2)+'\n')
        else:
            bundle = load_manifest(args.manifest)
            errors = validate_manifest(bundle)
            if errors:
                raise ValueError('; '.join(errors))
            if args.command == 'summary':
                result = summary(bundle)
            elif args.command == 'list':
                if args.kind == 'sources':
                    result = [{k:s[k] for k in ('id','title','kind','verification')} |
                              {'rights':s['rights']['status']} for s in bundle['sources']]
                else:
                    result = [{k:c[k] for k in ('id','source_id','status','play_type','split')} for c in bundle['clips']]
            elif args.command == 'validate':
                result = {'valid': True, **summary(bundle)}
            elif args.command == 'add':
                if args.source not in {s['id'] for s in bundle['sources']}:
                    raise ValueError('unknown source ID')
                if args.id in {c['id'] for c in bundle['clips']}:
                    raise ValueError('duplicate clip ID')
                asset = probe(args.path)
                # Reuse exact path, but update metadata only if checksum is unchanged.
                old = next((a for a in bundle['assets'] if a['path']==asset['path']),None)
                if old and old['sha256'] != asset['sha256']:
                    raise ValueError('existing asset changed; create a separate asset record')
                if old and old['source_id'] != args.source:
                    raise ValueError('existing asset source differs from requested source')
                asset['id'] = old['id'] if old else 'asset-'+asset['sha256'][:16]
                asset['source_id'] = args.source
                if not old:
                    bundle['assets'].append(asset)
                result = blank_clip(args.id,args.source,asset['id'],args.start,
                                    args.end if args.end is not None else asset['container_frame_count'])
                bundle['clips'].append(result); write_manifest(args.manifest,bundle)
            else:
                clip = next((c for c in bundle['clips'] if c['id']==args.clip_id),None)
                if clip is None:
                    raise ValueError('unknown clip ID')
                if args.command == 'show':
                    result = {'clip':clip,'qualification_blockers':qualification_blockers(bundle,clip)}
                elif args.command == 'annotate':
                    patch = load_manifest(args.input)
                    allowed = {'play_type','split','split_group','events','annotation','review','calibration'}
                    if not isinstance(patch,dict) or set(patch)-allowed:
                        raise ValueError('annotation may only update '+', '.join(sorted(allowed)))
                    proposed = copy.deepcopy(clip)
                    for key,value in patch.items():
                        if isinstance(value,dict) and isinstance(proposed.get(key),dict):
                            proposed[key].update(value)
                        else:
                            proposed[key]=value
                    proposed['status']='needs_annotation'
                    bundle['clips'][bundle['clips'].index(clip)] = proposed
                    write_manifest(args.manifest,bundle); result=proposed
                elif args.command == 'qualify':
                    blocks = qualification_blockers(bundle,clip)
                    result = {'clip_id':clip['id'],'qualified':not blocks,'blockers':blocks}
                    if args.commit and not blocks:
                        clip['status']='qualified'; write_manifest(args.manifest,bundle)
                    if blocks:
                        print(json.dumps(result,indent=2)); return 2
                else:
                    asset = next(a for a in bundle['assets'] if a['id']==clip['asset_id'])
                    if any(not clip['start_frame'] <= f < clip['end_frame_exclusive'] for f in args.frames):
                        raise ValueError('sample frame outside clip')
                    result=contact_sheet(asset,args.frames,args.output)
        print(json.dumps(result,indent=2,allow_nan=False))
        return 0
    except (ValueError, KeyError, OSError, ImportError) as error:
        parser.exit(1, str(error)+'\n')


if __name__ == '__main__':
    raise SystemExit(main())

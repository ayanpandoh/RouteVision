"""Frame annotation and annotated-video export (OpenCV). Chart rendering lives in the presentation layer (ui/charts.py)."""
import cv2

# BGR colours derived from the frontend tokens in frontend/src/index.css; a test fails if they drift.
TEAM_BGR = {0: (81, 134, 243), 1: (229, 210, 133), -1: (141, 145, 140)}
RECEIVER_BGR = (94, 213, 237)


def annotate_frame(frame, frame_tracks, teams: dict, receivers=(), show_ids=True, team_bgr=None):
    colors = team_bgr or TEAM_BGR
    out = frame.copy()
    for r in frame_tracks.itertuples():
        t = teams.get(int(r.track_id), -1)
        col = colors.get(t, colors[-1])
        is_rx = r.track_id in receivers
        p1, p2 = (int(r.x1), int(r.y1)), (int(r.x2), int(r.y2))
        outline = RECEIVER_BGR if is_rx else col
        thickness = 3 if is_rx else 1
        cv2.rectangle(out, p1, p2, (15, 22, 18), thickness + 2)
        cv2.rectangle(out, p1, p2, outline, thickness)
        if show_ids:
            label = ("RX " if is_rx else "") + str(int(r.track_id))
            (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
            lx = max(0, min(p1[0], out.shape[1] - tw - 6))
            ly = max(th + 5, p1[1] - 3)
            cv2.rectangle(out, (lx, ly-th-4), (lx+tw+5, ly+baseline+1), (15, 22, 18), -1)
            cv2.putText(out, label, (lx+2, ly-1), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                        RECEIVER_BGR if is_rx else (235, 241, 237), 1, cv2.LINE_AA)
    return out


def export_annotated_video(video, tracks, teams, out_path, receivers=(), max_frames=None, start_frame=0, end_frame=None):
    """Write an H.264 clip of frames [start_frame, end_frame] with annotations (avc1 plays in browsers; mp4v does not)."""
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w, h = int(cap.get(3)), int(cap.get(4))
    if start_frame:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
    from pathlib import Path
    import shutil, subprocess, tempfile
    target = Path(out_path)
    temp = target.with_name(target.stem + ".encoding.mp4")
    vw = cv2.VideoWriter(str(temp), cv2.VideoWriter_fourcc(*"avc1"), fps, (w, h))
    process, errors = None, None
    if not vw.isOpened():
        vw.release()
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            try:
                from imageio_ffmpeg import get_ffmpeg_exe
                ffmpeg = get_ffmpeg_exe()
            except (ImportError, RuntimeError):
                pass
        if not ffmpeg:
            cap.release()
            raise ValueError("H.264 encoder unavailable; install FFmpeg with libx264")
        errors = tempfile.TemporaryFile()
        process = subprocess.Popen([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pixel_format", "bgr24", "-video_size", f"{w}x{h}",
            "-framerate", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "fast",
            "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temp)],
            stdin=subprocess.PIPE, stderr=errors)
    by = {f: g for f, g in tracks.groupby("frame")}
    i = start_frame
    try:
        while True:
            ok, fr = cap.read()
            if not ok or (max_frames and i - start_frame >= max_frames) or (end_frame is not None and i > end_frame):
                break
            g = by.get(i)
            frame = annotate_frame(fr, g, teams, receivers) if g is not None else fr
            if process:
                process.stdin.write(frame.tobytes())
            else:
                vw.write(frame)
            i += 1
        if process:
            process.stdin.close()
            if process.wait() != 0:
                errors.seek(0)
                raise ValueError("Software H.264 encoding failed: " + errors.read().decode(errors="replace")[-400:])
        else:
            vw.release()
        if i == start_frame or not temp.exists() or temp.stat().st_size < 100:
            raise ValueError("No video frames were exported")
        temp.replace(target)
    finally:
        cap.release()
        if process:
            if process.poll() is None:
                process.kill(); process.wait()
            if errors: errors.close()
        else:
            vw.release()
        if temp.exists(): temp.unlink()
    return out_path

"""Detect whether the camera is really fixed (the MVP's core assumption).

Concept: track sparse corner features (Shi-Tomasi) between sampled frames with pyramidal
Lucas-Kanade optical flow (solves, per feature, the brightness-constancy equation
I_x u + I_y v = -I_t over a small window, coarse-to-fine). The MEDIAN feature displacement
is a robust estimate of global camera translation (moving players are outliers; the median
ignores them as long as most features are static background). Summing per-step shifts gives
cumulative drift. A fixed tripod gives ~0; handheld/panning footage drifts by hundreds of px.
Limitation: translation only (ignores zoom/rotation), and crowds moving in the background add
noise, so treat the number as an indicator, not exact camera pose.
"""
import cv2
import numpy as np


def estimate_drift(video: str, step: int = 10, width: int = 960, max_frames: int | None = None) -> dict:
    cap = cv2.VideoCapture(video)
    scale, prev, cum, i = None, None, np.zeros(2), 0
    path = [np.zeros(2)]
    while True:
        ok, f = cap.read()
        if not ok or (max_frames and i >= max_frames):
            break
        if i % step == 0:
            if scale is None:
                scale = width / f.shape[1]
            g = cv2.cvtColor(cv2.resize(f, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY)
            if prev is not None:
                p0 = cv2.goodFeaturesToTrack(prev, 400, 0.01, 8)
                if p0 is not None:
                    p1, st, _ = cv2.calcOpticalFlowPyrLK(prev, g, p0, None)
                    d = (p1 - p0)[st.ravel() == 1].reshape(-1, 2)
                    if len(d):
                        cum = cum + np.median(d, axis=0)
                path.append(cum.copy())
            prev = g
        i += 1
    cap.release()
    path = np.array(path)
    span = path.max(0) - path.min(0)
    return {"width_px": width, "path": path, "span_x_px": float(span[0]), "span_y_px": float(span[1]),
            "span_frac_of_width": float(span[0] / width), "is_fixed": bool(span.max() < 0.02 * width)}
